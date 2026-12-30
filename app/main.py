from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import secrets
import tempfile
import wave
from collections import deque
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client
from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

from app.config import get_settings
from app.db import SessionLocal, get_session, init_db
from app.models import Approval, Episode, Series, WorkflowEvent, WorkflowOutbox
from app.schemas import (
    ApprovalRequest,
    PlanReviewRequest,
    PublishRetryRequest,
    SeriesCreateRequest,
    WorkflowStarted,
)
from app.workflows.definitions import (
    EpisodeProductionWorkflow,
    SeriesProductionWorkflow,
    YouTubePublishWorkflow,
)

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)
_temporal_client: Client | None = None
_rate_limit_lock = asyncio.Lock()
_rate_windows: dict[str, deque[float]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _temporal_client
    await init_db()
    try:
        _temporal_client = await Client.connect(settings.temporal_address, namespace=settings.temporal_namespace)
    except Exception as exc:
        _temporal_client = None
        logger.warning("Temporal is unavailable at API startup; workflow outbox will retry: %s", type(exc).__name__)
    dispatcher = asyncio.create_task(_dispatch_workflow_outbox())
    yield
    dispatcher.cancel()
    try:
        await dispatcher
    except asyncio.CancelledError:
        pass
    _temporal_client = None


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)


async def _check_workflow_admission(session: AsyncSession) -> None:
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtext('creator_factory_workflow_admission'))"))
    pending = await session.scalar(
        select(func.count(WorkflowOutbox.id)).where(WorkflowOutbox.status == "PENDING")
    )
    if int(pending or 0) >= settings.workflow_outbox_max_pending:
        raise HTTPException(status_code=429, detail="Workflow queue is full; retry after pending work is dispatched")


async def _check_rate_limit(request: Request, operation: str, limit: int) -> None:
    now = monotonic()
    authorization = request.headers.get("authorization", "")
    principal = hashlib.sha256(authorization.encode("utf-8")).hexdigest()[:16]
    peer = request.client.host if request.client else "unknown"
    key = f"{operation}:{peer}:{principal}"
    async with _rate_limit_lock:
        window = _rate_windows.setdefault(key, deque())
        while window and window[0] <= now - 60:
            window.popleft()
        if len(window) >= limit:
            retry_after = max(1, int(60 - (now - window[0])))
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit reached for {operation}; retry later",
                headers={"Retry-After": str(retry_after)},
            )
        window.append(now)
        if len(_rate_windows) > 4096:
            expired = [name for name, values in _rate_windows.items() if not values or values[-1] <= now - 60]
            for name in expired:
                _rate_windows.pop(name, None)
            while len(_rate_windows) > 4096:
                oldest = min(_rate_windows, key=lambda name: _rate_windows[name][-1])
                _rate_windows.pop(oldest, None)


async def _dispatch_workflow_outbox() -> None:
    global _temporal_client
    workflow_types = {
        "series": SeriesProductionWorkflow,
        "episode": EpisodeProductionWorkflow,
        "youtube_publish": YouTubePublishWorkflow,
    }
    while True:
        client = _temporal_client
        if client is None:
            try:
                client = await Client.connect(settings.temporal_address, namespace=settings.temporal_namespace)
                _temporal_client = client
            except Exception as exc:
                logger.warning("Temporal reconnect failed: %s", type(exc).__name__)
                await asyncio.sleep(5)
                continue
        try:
            async with SessionLocal() as session:
                row = await session.scalar(
                    select(WorkflowOutbox)
                    .where(
                        WorkflowOutbox.status == "PENDING",
                        WorkflowOutbox.next_attempt_at <= datetime.now(UTC),
                    )
                    .order_by(WorkflowOutbox.created_at)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
                if row is not None:
                    workflow_type = workflow_types.get(row.workflow_type)
                    if workflow_type is None:
                        row.status = "FAILED"
                        row.last_error = f"Unknown workflow type: {row.workflow_type}"
                    else:
                        try:
                            handle = await client.start_workflow(
                                workflow_type.run,
                                args=row.args,
                                id=row.workflow_id,
                                task_queue=row.task_queue,
                                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                                id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
                                rpc_timeout=timedelta(seconds=10),
                            )
                            row.status = "DISPATCHED"
                            row.run_id = handle.result_run_id
                            row.last_error = ""
                        except Exception as exc:
                            try:
                                # A previous dispatch may have reached Temporal before the
                                # database commit failed. Reconcile by stable workflow ID.
                                existing = await client.get_workflow_handle(row.workflow_id).describe()
                            except Exception:
                                row.attempts += 1
                                row.last_error = type(exc).__name__
                                row.next_attempt_at = datetime.now(UTC) + timedelta(seconds=min(2 ** min(row.attempts, 8), 300))
                                _temporal_client = None
                            else:
                                row.status = "DISPATCHED"
                                row.run_id = existing.run_id
                                row.last_error = ""
                    await session.commit()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Workflow outbox dispatch failed")
        await asyncio.sleep(1)


async def authorize(authorization: str | None = Header(default=None)) -> None:
    expected = settings.api_bearer_token
    if not expected or expected.startswith("CHANGE_ME"):
        logger.error("API_BEARER_TOKEN is missing or still a placeholder; refusing protected API access")
        raise HTTPException(status_code=503, detail="API authentication is not configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid bearer token")
    supplied = authorization[7:]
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
        "status": "ok" if db_ok and _temporal_client is not None and model_health.get("ok") and model_health.get("text_model_available") and model_health.get("vision_model_available") and model_health.get("audit_model_available", True) else "degraded",
        "database": db_ok,
        "temporal": _temporal_client is not None,
        "ollama": model_health,
        "text_model": settings.ollama_text_model,
        "vision_model": settings.ollama_vision_model,
        "audit_model": settings.ollama_audit_model or settings.ollama_text_model,
    }


@app.post("/api/v1/series", response_model=WorkflowStarted, dependencies=[Depends(authorize)])
async def create_series(payload: SeriesCreateRequest, request: Request, session: AsyncSession = Depends(get_session)) -> WorkflowStarted:
    await _check_rate_limit(request, "series", settings.api_series_requests_per_minute)
    await _check_workflow_admission(session)
    series_id = str(uuid4())
    workflow_id = f"series-production-{series_id}"
    request = payload.model_dump(mode="json")
    record = Series(
        id=series_id, topic=payload.topic, channel_name=payload.channel_name,
        audience_level=payload.audience_level, language=payload.language, style=payload.style,
        narration_mode=payload.narration_mode, reference_urls=payload.model_dump(mode="json")["reference_urls"], status="PLANNING",
    )
    session.add(record)
    session.add(WorkflowOutbox(
        workflow_id=workflow_id,
        workflow_type="series",
        args=[request, series_id],
        task_queue=settings.temporal_task_queue,
    ))
    await session.commit()
    return WorkflowStarted(workflow_id=workflow_id, status="QUEUED")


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


@app.post("/api/v1/series/{series_id}/approve-plan", dependencies=[Depends(authorize)])
async def approve_series_plan(
    series_id: str,
    payload: PlanReviewRequest,
    session: AsyncSession = Depends(get_session),
) -> dict:
    series = await session.scalar(select(Series).where(Series.id == series_id).with_for_update())
    if series is None:
        raise HTTPException(status_code=404, detail="Series not found")
    if series.status != "PLAN_REVIEW_REQUIRED" or not series.plan:
        raise HTTPException(status_code=409, detail=f"Series plan cannot be approved from status {series.status}")
    if not payload.confirm_plan_with_audit_warnings:
        raise HTTPException(status_code=400, detail="Explicit confirmation of the plan review is required")
    if not secrets.compare_digest(payload.approved_by, settings.api_approver_id):
        raise HTTPException(status_code=403, detail="Approval actor does not match the configured API approver")
    series.status = "PLAN_APPROVED"
    series.plan_audit = {
        **(series.plan_audit or {}),
        "human_review": {
            "approved_by": payload.approved_by,
            "notes": payload.notes,
            "approved_with_audit_warnings": True,
        },
    }
    session.add(WorkflowEvent(
        workflow_id=f"series-plan-review-{series_id}",
        entity_id=series_id,
        stage="plan_human_review",
        status="APPROVED_WITH_AUDIT_WARNINGS",
        detail={"approved_by": payload.approved_by, "notes": payload.notes},
    ))
    await session.commit()
    return {"series_id": series_id, "status": series.status, "message": "Plan approved; episodes can now be started individually."}


@app.post("/api/v1/series/{series_id}/episodes/{episode_number}/produce", dependencies=[Depends(authorize)])
async def produce_episode(series_id: str, episode_number: int, request: Request, session: AsyncSession = Depends(get_session)) -> dict:
    await _check_rate_limit(request, "episode", settings.api_episode_requests_per_minute)
    episode = await session.scalar(select(Episode).where(Episode.series_id == series_id, Episode.episode_number == episode_number).with_for_update())
    if episode is None:
        raise HTTPException(status_code=404, detail="Episode not found")
    if episode.status not in {"PLANNED", "RESEARCH_BLOCKED", "CONTENT_GENERATION_FAILED", "CONTENT_REVIEW_REQUIRED", "SCRIPT_GENERATION_FAILED", "SCRIPT_REVIEW_REQUIRED", "RENDER_FAILED", "VIDEO_QA_ERROR", "VIDEO_QA_FAILED", "CONTENT_AUDIT_FAILED", "SCRIPT_AUDIT_FAILED"}:
        raise HTTPException(status_code=409, detail=f"Episode cannot be started from status {episode.status}")
    series = await session.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Series not found")
    if series.status != "PLAN_APPROVED":
        raise HTTPException(status_code=409, detail=f"Series plan must be PLAN_APPROVED; current status: {series.status}")
    await _check_workflow_admission(session)
    narration_mode = series.narration_mode
    workflow_id = f"episode-production-{episode.id}-{uuid4().hex[:8]}"
    episode.status = "QUEUED"
    episode.active_workflow_id = workflow_id
    session.add(WorkflowOutbox(
        workflow_id=workflow_id,
        workflow_type="episode",
        args=[series_id, episode_number, narration_mode],
        task_queue=settings.temporal_task_queue,
    ))
    await session.commit()
    return {"workflow_id": workflow_id, "run_id": None, "episode_id": episode.id, "status": "QUEUED"}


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
async def upload_voiceover(episode_id: str, request: Request, file: UploadFile = File(...), session: AsyncSession = Depends(get_session)) -> dict:
    await _check_rate_limit(request, "voiceover", settings.api_uploads_per_minute)
    episode = await session.get(Episode, episode_id)
    if episode is None:
        raise HTTPException(status_code=404, detail="Episode not found")
    if file.content_type not in {"audio/wav", "audio/x-wav", "audio/wave", "application/octet-stream"}:
        raise HTTPException(status_code=415, detail="Upload a WAV narration file")
    voice_dir = settings.workspace_dir / "voiceovers"
    voice_dir.mkdir(parents=True, exist_ok=True)
    path = voice_dir / f"{episode.id}.wav"
    max_bytes = 150 * 1024 * 1024
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=f".{episode.id}.", suffix=".upload", dir=voice_dir)
    tmp_path = Path(tmp_name)
    size = 0
    try:
        with os.fdopen(tmp_fd, "wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(status_code=413, detail="Voiceover must be at most 150 MB")
                output.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="Voiceover must not be empty")
        try:
            with wave.open(str(tmp_path), "rb") as wav:
                if wav.getnframes() <= 0 or wav.getframerate() <= 0 or wav.getnchannels() not in {1, 2}:
                    raise ValueError("WAV must contain non-empty mono or stereo audio")
                if wav.getnframes() / wav.getframerate() > 3 * 60 * 60:
                    raise ValueError("WAV narration may not exceed three hours")
        except (wave.Error, EOFError, ValueError) as exc:
            raise HTTPException(status_code=415, detail="Upload must be a valid mono or stereo WAV file") from exc
        os.replace(tmp_path, path)
        episode.voiceover_path = str(path)
        await session.commit()
    finally:
        tmp_path.unlink(missing_ok=True)
        await file.close()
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
    return {"episode_id": episode.id, "voiceover_path": str(path), "bytes": size, "signal_sent": signal_sent, "message": "Voiceover saved. A manual-narration episode will resume automatically when its workflow is waiting."}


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
async def approve_episode(episode_id: str, payload: ApprovalRequest, request: Request, session: AsyncSession = Depends(get_session)) -> dict:
    await _check_rate_limit(request, "publish", settings.api_publish_requests_per_minute)
    episode = await session.scalar(select(Episode).where(Episode.id == episode_id).with_for_update())
    if episode is None:
        raise HTTPException(status_code=404, detail="Episode not found")
    if episode.status != "AWAITING_HUMAN_APPROVAL":
        raise HTTPException(status_code=409, detail=f"Episode must be AWAITING_HUMAN_APPROVAL; current status: {episode.status}")
    if not episode.video_qa or not episode.video_qa.get("passed"):
        raise HTTPException(status_code=409, detail="Video QA has not passed")
    if not payload.confirm_public_schedule:
        raise HTTPException(status_code=400, detail="Public schedule confirmation is required")
    if not secrets.compare_digest(payload.approved_by, settings.api_approver_id):
        raise HTTPException(status_code=403, detail="Approval actor does not match the configured API approver")
    if not Path(settings.youtube_client_secrets_file).is_file() or not Path(settings.youtube_token_file).is_file():
        raise HTTPException(status_code=424, detail="YouTube OAuth is not configured. Complete the local OAuth setup before approving a public schedule.")
    await _check_workflow_admission(session)
    approval = Approval(
        episode_id=episode_id,
        approved_by=payload.approved_by,
        notes=payload.notes,
        confirm_public_schedule=True,
    )
    session.add(approval)
    episode.status = "APPROVED_FOR_SCHEDULING"
    workflow_id = f"youtube-publish-{episode_id}"
    session.add(WorkflowOutbox(
        workflow_id=workflow_id,
        workflow_type="youtube_publish",
        args=[episode_id],
        task_queue=settings.temporal_task_queue,
    ))
    await session.commit()
    return {"workflow_id": workflow_id, "run_id": None, "status": "QUEUED_FOR_UPLOAD_AND_SCHEDULE", "approval_id": approval.id}


@app.post("/api/v1/episodes/{episode_id}/publish-retry", dependencies=[Depends(authorize)])
async def retry_publish_postprocessing(
    episode_id: str,
    payload: PublishRetryRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _check_rate_limit(request, "publish", settings.api_publish_requests_per_minute)
    episode = await session.scalar(select(Episode).where(Episode.id == episode_id).with_for_update())
    if episode is None:
        raise HTTPException(status_code=404, detail="Episode not found")
    if not payload.confirm_resume:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to resume publishing")
    if not episode.youtube_video_id or not episode.scheduled_publish_at:
        raise HTTPException(status_code=409, detail="No persisted YouTube video and schedule are available to resume")
    if episode.status not in {"UPLOAD_POSTPROCESSING_FAILED", "PUBLISH_RESULT_UNKNOWN"}:
        raise HTTPException(status_code=409, detail=f"Publishing cannot be resumed from status {episode.status}")
    await _check_workflow_admission(session)
    workflow_id = f"youtube-publish-{episode_id}-resume-{uuid4().hex[:8]}"
    episode.status = "UPLOAD_POSTPROCESSING"
    session.add(WorkflowOutbox(
        workflow_id=workflow_id,
        workflow_type="youtube_publish",
        args=[episode_id],
        task_queue=settings.temporal_task_queue,
    ))
    await session.commit()
    return {"workflow_id": workflow_id, "run_id": None, "status": "QUEUED_FOR_PUBLISH_RESUME"}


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
