from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from app.config import get_settings
from app.db import get_session, init_db
from app.models import Approval, Episode, Series, WorkflowEvent
from app.schemas import ApprovalRequest, SeriesCreateRequest, WorkflowStarted
from app.workflows.definitions import (
    EpisodeProductionWorkflow,
    SeriesProductionWorkflow,
    YouTubePublishWorkflow,
)

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)
_temporal_client: Client | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _temporal_client
    await init_db()
    _temporal_client = await Client.connect(settings.temporal_address, namespace=settings.temporal_namespace)
    yield
    _temporal_client = None


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)


async def authorize(authorization: str | None = Header(default=None)) -> None:
    expected = settings.api_bearer_token
    if not expected:
        return  # safe only because Compose binds the API to 127.0.0.1 by default
    supplied = authorization.removeprefix("Bearer ") if authorization else ""
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Missing or invalid bearer token")


def temporal_client() -> Client:
    if _temporal_client is None:
        raise HTTPException(status_code=503, detail="Temporal workflow service is not ready")
    return _temporal_client


@app.get("/", response_class=HTMLResponse)
async def dashboard() -> HTMLResponse:
    return FileResponse(Path(__file__).parent / "templates" / "index.html")


@app.get("/health")
async def health(session: AsyncSession = Depends(get_session)) -> dict:
    try:
        await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        db_ok = False
        logger.exception("Database health check failed: %s", exc)
    from app.services.ollama_gateway import OllamaGateway

    llm = OllamaGateway()
    try:
        model_health = await llm.health()
    finally:
        await llm.close()
    return {
        "status": "ok" if db_ok and _temporal_client is not None and model_health.get("ok") and model_health.get("text_model_available") and model_health.get("vision_model_available") else "degraded",
        "database": db_ok,
        "temporal": _temporal_client is not None,
        "ollama": model_health,
        "text_model": settings.ollama_text_model,
        "vision_model": settings.ollama_vision_model,
    }


@app.post("/api/v1/series", response_model=WorkflowStarted, dependencies=[Depends(authorize)])
async def create_series(payload: SeriesCreateRequest, session: AsyncSession = Depends(get_session)) -> WorkflowStarted:
    series_id = str(uuid4())
    workflow_id = f"series-production-{series_id}"
    request = payload.model_dump(mode="json")
    record = Series(
        id=series_id, topic=payload.topic, channel_name=payload.channel_name,
        audience_level=payload.audience_level, language=payload.language, style=payload.style,
        narration_mode=payload.narration_mode, reference_urls=payload.reference_urls, status="PLANNING",
    )
    session.add(record)
    await session.commit()
    client = temporal_client()
    try:
        handle = await client.start_workflow(
            SeriesProductionWorkflow.run,
            args=[request, series_id],
            id=workflow_id,
            task_queue=settings.temporal_task_queue,
        )
    except Exception:
        record.status = "PLANNING_FAILED"
        await session.commit()
        raise
    return WorkflowStarted(workflow_id=workflow_id, run_id=handle.result_run_id, status="STARTED")


@app.get("/api/v1/series", dependencies=[Depends(authorize)])
async def list_series(session: AsyncSession = Depends(get_session)) -> list[dict]:
    rows = (await session.scalars(select(Series).order_by(Series.created_at.desc()).limit(100))).all()
    return [{"id": r.id, "topic": r.topic, "title": r.title, "status": r.status, "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/v1/series/{series_id}", dependencies=[Depends(authorize)])
async def get_series(series_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    series = await session.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Series not found. The workflow may still be planning; retry shortly.")
    episodes = (await session.scalars(select(Episode).where(Episode.series_id == series_id).order_by(Episode.episode_number))).all()
    return {
        "id": series.id,
        "topic": series.topic,
        "title": series.title,
        "description": series.description,
        "narration_mode": series.narration_mode,
        "status": series.status,
        "plan": series.plan,
        "plan_audit": series.plan_audit,
        "episodes": [
            {
                "id": e.id,
                "episode_number": e.episode_number,
                "title": e.title,
                "status": e.status,
                "video_path": e.video_path,
                "youtube_video_id": e.youtube_video_id,
                "scheduled_publish_at": e.scheduled_publish_at.isoformat() if e.scheduled_publish_at else None,
            }
            for e in episodes
        ],
    }


@app.post("/api/v1/series/{series_id}/episodes/{episode_number}/produce", dependencies=[Depends(authorize)])
async def produce_episode(series_id: str, episode_number: int, session: AsyncSession = Depends(get_session)) -> dict:
    episode = await session.scalar(select(Episode).where(Episode.series_id == series_id, Episode.episode_number == episode_number).with_for_update())
    if episode is None:
        raise HTTPException(status_code=404, detail="Episode not found")
    if episode.status not in {"PLANNED", "RESEARCH_BLOCKED", "CONTENT_GENERATION_FAILED", "CONTENT_REVIEW_REQUIRED", "SCRIPT_GENERATION_FAILED", "SCRIPT_REVIEW_REQUIRED", "RENDER_FAILED", "VIDEO_QA_ERROR", "VIDEO_QA_FAILED", "CONTENT_AUDIT_FAILED", "SCRIPT_AUDIT_FAILED"}:
        raise HTTPException(status_code=409, detail=f"Episode cannot be started from status {episode.status}")
    series = await session.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Series not found")
    narration_mode = series.narration_mode
    episode.status = "QUEUED"
    await session.commit()
    workflow_id = f"episode-production-{episode.id}-{uuid4().hex[:8]}"
    episode.active_workflow_id = workflow_id
    await session.commit()
    try:
        handle = await temporal_client().start_workflow(
            EpisodeProductionWorkflow.run,
            args=[series_id, episode_number, narration_mode],
            id=workflow_id,
            task_queue=settings.temporal_task_queue,
        )
    except Exception:
        episode.status = "PLANNED"
        episode.active_workflow_id = None
        await session.commit()
        raise
    return {"workflow_id": workflow_id, "run_id": handle.result_run_id, "episode_id": episode.id, "status": "STARTED"}


@app.get("/api/v1/episodes/{episode_id}", dependencies=[Depends(authorize)])
async def get_episode(episode_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    episode = await session.get(Episode, episode_id)
    if episode is None:
        raise HTTPException(status_code=404, detail="Episode not found")
    return {
        "id": episode.id,
        "series_id": episode.series_id,
        "episode_number": episode.episode_number,
        "title": episode.title,
        "status": episode.status,
        "active_workflow_id": episode.active_workflow_id,
        "research": episode.research,
        "content": episode.content,
        "content_audit": episode.content_audit,
        "script": episode.script,
        "script_audit": episode.script_audit,
        "video_qa": episode.video_qa,
        "video_path": episode.video_path,
        "thumbnail_path": episode.thumbnail_path,
        "voiceover_path": episode.voiceover_path,
        "youtube_video_id": episode.youtube_video_id,
        "scheduled_publish_at": episode.scheduled_publish_at.isoformat() if episode.scheduled_publish_at else None,
    }


@app.post("/api/v1/episodes/{episode_id}/voiceover", dependencies=[Depends(authorize)])
async def upload_voiceover(episode_id: str, file: UploadFile = File(...), session: AsyncSession = Depends(get_session)) -> dict:
    episode = await session.get(Episode, episode_id)
    if episode is None:
        raise HTTPException(status_code=404, detail="Episode not found")
    if file.content_type not in {"audio/wav", "audio/x-wav", "audio/wave", "application/octet-stream"}:
        raise HTTPException(status_code=415, detail="Upload a WAV narration file")
    content = await file.read()
    if not content or len(content) > 150 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Voiceover must be non-empty and at most 150 MB")
    voice_dir = settings.workspace_dir / "voiceovers"
    voice_dir.mkdir(parents=True, exist_ok=True)
    path = voice_dir / f"{episode.id}.wav"
    path.write_bytes(content)
    episode.voiceover_path = str(path)
    await session.commit()
    workflow_id = episode.active_workflow_id
    signal_sent = False
    try:
        if not workflow_id:
            raise RuntimeError("No active episode workflow is recorded")
        handle = temporal_client().get_workflow_handle(workflow_id)
        await handle.signal(EpisodeProductionWorkflow.voiceover_uploaded)
        signal_sent = True
    except Exception as exc:
        # The file remains in the shared workspace. If the child workflow has not started waiting yet,
        # its has_voiceover activity will detect it before the wait condition.
        logger.info("Voiceover saved; workflow signal not delivered (%s). File existence is durable.", type(exc).__name__)
    return {"episode_id": episode.id, "voiceover_path": str(path), "bytes": len(content), "signal_sent": signal_sent, "message": "Voiceover saved. A manual-narration episode will resume automatically when its workflow is waiting."}


@app.get("/api/v1/episodes/{episode_id}/video", dependencies=[Depends(authorize)])
async def download_episode_video(episode_id: str, session: AsyncSession = Depends(get_session)) -> FileResponse:
    episode = await session.get(Episode, episode_id)
    if episode is None or not episode.video_path or not Path(episode.video_path).is_file():
        raise HTTPException(status_code=404, detail="Rendered video is not available")
    return FileResponse(episode.video_path, media_type="video/mp4", filename=f"episode_{episode.episode_number:02d}.mp4")


@app.get("/api/v1/episodes/{episode_id}/thumbnail", dependencies=[Depends(authorize)])
async def download_episode_thumbnail(episode_id: str, session: AsyncSession = Depends(get_session)) -> FileResponse:
    episode = await session.get(Episode, episode_id)
    if episode is None or not episode.thumbnail_path or not Path(episode.thumbnail_path).is_file():
        raise HTTPException(status_code=404, detail="Thumbnail is not available")
    return FileResponse(episode.thumbnail_path, media_type="image/png", filename=f"episode_{episode.episode_number:02d}_thumbnail.png")


@app.post("/api/v1/episodes/{episode_id}/approve", dependencies=[Depends(authorize)])
async def approve_episode(episode_id: str, payload: ApprovalRequest, session: AsyncSession = Depends(get_session)) -> dict:
    episode = await session.get(Episode, episode_id)
    if episode is None:
        raise HTTPException(status_code=404, detail="Episode not found")
    if episode.status != "AWAITING_HUMAN_APPROVAL":
        raise HTTPException(status_code=409, detail=f"Episode must be AWAITING_HUMAN_APPROVAL; current status: {episode.status}")
    if not episode.video_qa or not episode.video_qa.get("passed"):
        raise HTTPException(status_code=409, detail="Video QA has not passed")
    if not payload.confirm_public_schedule:
        raise HTTPException(status_code=400, detail="Public schedule confirmation is required")
    if not Path(settings.youtube_client_secrets_file).is_file() or not Path(settings.youtube_token_file).is_file():
        raise HTTPException(status_code=424, detail="YouTube OAuth is not configured. Complete the local OAuth setup before approving a public schedule.")
    approval = Approval(
        episode_id=episode_id,
        approved_by=payload.approved_by,
        notes=payload.notes,
        confirm_public_schedule=True,
    )
    session.add(approval)
    episode.status = "APPROVED_FOR_SCHEDULING"
    await session.commit()
    workflow_id = f"youtube-publish-{episode_id}-{uuid4().hex[:8]}"
    try:
        handle = await temporal_client().start_workflow(
            YouTubePublishWorkflow.run,
            args=[episode_id],
            id=workflow_id,
            task_queue=settings.temporal_task_queue,
        )
    except Exception:
        await session.delete(approval)
        episode.status = "AWAITING_HUMAN_APPROVAL"
        await session.commit()
        raise
    return {"workflow_id": workflow_id, "run_id": handle.result_run_id, "status": "UPLOAD_AND_SCHEDULE_STARTED", "approval_id": approval.id}


@app.get("/api/v1/metrics", dependencies=[Depends(authorize)])
async def get_metrics(session: AsyncSession = Depends(get_session)) -> dict:
    from sqlalchemy import case, func

    from app.models import LLMUsage

    totals = (await session.execute(
        select(
            func.count(LLMUsage.id),
            func.coalesce(func.sum(LLMUsage.prompt_tokens), 0),
            func.coalesce(func.sum(LLMUsage.completion_tokens), 0),
            func.coalesce(func.sum(LLMUsage.total_duration_ns), 0),
            func.coalesce(func.sum(case((LLMUsage.success.is_(True), 1), else_=0)), 0),
        )
    )).one()
    status_rows = (await session.execute(
        select(Episode.status, func.count(Episode.id)).group_by(Episode.status).order_by(Episode.status)
    )).all()
    purpose_rows = (await session.execute(
        select(
            LLMUsage.purpose,
            func.count(LLMUsage.id),
            func.coalesce(func.sum(LLMUsage.total_duration_ns), 0),
            func.coalesce(func.sum(LLMUsage.prompt_tokens), 0),
            func.coalesce(func.sum(LLMUsage.completion_tokens), 0),
        ).group_by(LLMUsage.purpose).order_by(LLMUsage.purpose)
    )).all()
    return {
        "llm_calls": int(totals[0] or 0),
        "prompt_tokens": int(totals[1] or 0),
        "completion_tokens": int(totals[2] or 0),
        "total_model_duration_ns": int(totals[3] or 0),
        "successful_llm_calls": int(totals[4] or 0),
        "failed_llm_calls": max(0, int(totals[0] or 0) - int(totals[4] or 0)),
        "episode_status_counts": {str(status): int(count) for status, count in status_rows},
        "llm_purpose_breakdown": {
            str(purpose): {"calls": int(count), "duration_ns": int(duration), "prompt_tokens": int(prompt), "completion_tokens": int(completion)}
            for purpose, count, duration, prompt, completion in purpose_rows
        },
        "note": "Local telemetry only; token counts and durations are Ollama-reported metrics, not wall-clock billing data. Purpose buckets are not a substitute for a full tracing backend.",
    }


@app.get("/api/v1/events", dependencies=[Depends(authorize)])
async def list_events(limit: int = 100, session: AsyncSession = Depends(get_session)) -> list[dict]:
    rows = (await session.scalars(select(WorkflowEvent).order_by(WorkflowEvent.created_at.desc()).limit(min(max(limit, 1), 500)))).all()
    return [{"id": r.id, "workflow_id": r.workflow_id, "entity_id": r.entity_id, "stage": r.stage, "status": r.status, "detail": r.detail, "created_at": r.created_at.isoformat()} for r in rows]
