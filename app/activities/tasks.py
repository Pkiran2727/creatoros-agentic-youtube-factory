from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.agents.graphs import create_content_graph, create_script_graph, create_series_graph
from app.agents.lesson_writer import LessonWriter
from app.agents.planner import SeriesPlanner
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.models import Episode, Series, WorkflowEvent
from app.schemas import EpisodeContent, EpisodeScript, SeriesPlan
from app.services.ollama_gateway import OllamaGateway
from app.services.research import ResearchService

logger = logging.getLogger(__name__)
settings = get_settings()


def _series_workspace(series_id: str) -> Path:
    path = settings.workspace_dir / "series" / series_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def _episode_workspace(series_id: str, episode_number: int) -> Path:
    path = _series_workspace(series_id) / f"episode_{episode_number:02d}"
    path.mkdir(parents=True, exist_ok=True)
    return path


async def _event(workflow_id: str, entity_id: str, stage: str, status: str, detail: dict | None = None) -> None:
    async with SessionLocal() as session:
        session.add(WorkflowEvent(workflow_id=workflow_id, entity_id=entity_id, stage=stage, status=status, detail=detail or {}))
        await session.commit()


async def generate_series_plan(request: dict[str, Any], series_id: str) -> dict[str, Any]:
    await init_db()
    llm = OllamaGateway()
    try:
        graph = create_series_graph(llm)
        state = await graph.ainvoke({"request": request, "revisions": 0})
        data = state["plan"]
        audit = state["audit"]
        (_series_workspace(series_id) / "series_plan.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        (_series_workspace(series_id) / "series_plan_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
        await _event(series_id, series_id, "series_plan", "GENERATED", {"episode_count": len(data["episodes"]), "audit_passed": audit.get("passed"), "revisions": state.get("revisions", 0)})
        return {"plan": data, "audit": audit}
    finally:
        await llm.close()


async def audit_series_plan(request: dict[str, Any], plan_data: dict[str, Any], series_id: str) -> dict[str, Any]:
    llm = OllamaGateway()
    try:
        result = await SeriesPlanner(llm).audit_plan(request, SeriesPlan.model_validate(plan_data))
        audit = result.model_dump(mode="json")
        (_series_workspace(series_id) / "series_plan_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
        await _event(series_id, series_id, "series_plan_audit", "PASSED" if result.passed else "FAILED", audit)
        return audit
    finally:
        await llm.close()


async def revise_series_plan(request: dict[str, Any], plan_data: dict[str, Any], audit_data: dict[str, Any], series_id: str) -> dict[str, Any]:
    llm = OllamaGateway()
    try:
        plan = SeriesPlan.model_validate(plan_data)
        prompt = f"Revise the complete ten-episode plan. Keep good parts, fix every finding, preserve distinct learning outcomes.\nRequest: {request}\nCurrent plan: {plan.model_dump_json(indent=2)}\nAudit: {audit_data}"
        revised = await llm.generate_json(
            system="You are a curriculum architect revising a ten-video plan after an independent audit. Return only a valid SeriesPlan. Do not add unsupported version claims.",
            prompt=prompt,
            schema=SeriesPlan,
            temperature=0.15,
        )
        data = revised.model_dump(mode="json")
        (_series_workspace(series_id) / "series_plan.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        await _event(series_id, series_id, "series_plan_revision", "REVISED", {"audit_findings": audit_data.get("findings", [])})
        return data
    finally:
        await llm.close()


async def save_series(request: dict[str, Any], plan_data: dict[str, Any], audit_data: dict[str, Any], series_id: str) -> dict[str, Any]:
    plan = SeriesPlan.model_validate(plan_data)
    async with SessionLocal() as session:
        record = await session.get(Series, series_id)
        if record is None:
            record = Series(id=series_id, topic=request["topic"])
            session.add(record)
        # The API pre-creates the Series row before starting the durable workflow; always
        # write the generated title/description, not only in the fallback-create branch.
        record.topic = request["topic"]
        record.title = plan.series_title
        record.description = plan.series_description
        record.channel_name = request.get("channel_name", "ItsPrasanna")
        record.audience_level = request.get("audience_level", "")
        record.language = request.get("language", "English")
        record.style = request.get("style", "")
        record.narration_mode = request.get("narration_mode", "auto")
        record.reference_urls = request.get("reference_urls", [])
        record.plan = plan_data
        record.plan_audit = audit_data
        record.status = "PLAN_APPROVED" if audit_data.get("passed") else "PLAN_REVIEW_REQUIRED"
        # Persist the planned episode rows even when the LLM audit is inconclusive. A
        # human can review/approve the stored plan through the API before starting work.
        for spec in plan.episodes:
            exists = await session.scalar(select(Episode).where(Episode.series_id == series_id, Episode.episode_number == spec.episode_number))
            if exists is None:
                session.add(Episode(series_id=series_id, episode_number=spec.episode_number, title=spec.title, spec=spec.model_dump(mode="json"), status="PLANNED"))
        await session.commit()
    await _event(series_id, series_id, "series_saved", "COMPLETED", {"status": record.status})
    return {"series_id": series_id, "title": plan.series_title, "status": record.status, "episodes": 10, "audit": audit_data}


async def load_episode(series_id: str, episode_number: int) -> tuple[Series, Episode]:
    async with SessionLocal() as session:
        series = await session.get(Series, series_id)
        episode = await session.scalar(select(Episode).where(Episode.series_id == series_id, Episode.episode_number == episode_number))
        if series is None or episode is None:
            raise ValueError("Series or episode not found")
        # Detach-friendly: JSON fields are plain dictionaries; make shallow copies before session closes.
        return series, episode


async def research_episode(series_id: str, episode_number: int, workflow_id: str) -> dict[str, Any]:
    series, episode = await load_episode(series_id, episode_number)
    researcher = ResearchService()
    try:
        sources = await researcher.gather(series.topic, episode.title, series.reference_urls or [])
    finally:
        await researcher.close()
    result = {"sources": sources, "query": f"{series.topic}: {episode.title}"}
    path = _episode_workspace(series_id, episode_number) / "research.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    async with SessionLocal() as session:
        current = await session.get(Episode, episode.id)
        current.research = result
        current.status = "RESEARCHED"
        await session.commit()
    await _event(workflow_id, episode.id, "research", "COMPLETED", {"source_count": len(sources)})
    return result


async def draft_episode_content(series_id: str, episode_number: int, research: dict[str, Any], audit_findings: list[dict] | None = None, workflow_id: str = "") -> dict[str, Any]:
    series, episode = await load_episode(series_id, episode_number)
    llm = OllamaGateway()
    try:
        previous = json.dumps((series.plan or {}).get("episodes", [])[: episode_number - 1], ensure_ascii=False)
        graph = create_content_graph(llm)
        state = await graph.ainvoke({
            "episode": episode.spec,
            "research": research["sources"],
            "previous_context": previous,
            "audit": {"findings": audit_findings or []},
            "revisions": 0,
        })
        data = state["content"]
        audit = state["audit"]
    finally:
        await llm.close()
    episode_dir = _episode_workspace(series_id, episode_number)
    (episode_dir / "lesson_content.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    (episode_dir / "content_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    async with SessionLocal() as session:
        current = await session.get(Episode, episode.id)
        current.content = data
        current.content_audit = audit
        current.status = "CONTENT_APPROVED" if audit.get("passed") else "CONTENT_REVIEW_REQUIRED"
        await session.commit()
    await _event(workflow_id or f"episode-{episode.id}", episode.id, "content_graph", "PASSED" if audit.get("passed") else "FAILED", {"revision_count": state.get("revisions", 0), "score": audit.get("score"), "severity": audit.get("severity"), "summary": audit.get("summary")})
    return {"content": data, "audit": audit, "revisions": state.get("revisions", 0)}


async def audit_episode_content(series_id: str, episode_number: int, content_data: dict[str, Any], research: dict[str, Any], workflow_id: str) -> dict[str, Any]:
    series, episode = await load_episode(series_id, episode_number)
    llm = OllamaGateway()
    try:
        result = await LessonWriter(llm).audit_lesson(episode.spec, EpisodeContent.model_validate(content_data), research["sources"])
        audit = result.model_dump(mode="json")
    finally:
        await llm.close()
    (_episode_workspace(series_id, episode_number) / "content_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    async with SessionLocal() as session:
        current = await session.get(Episode, episode.id)
        current.content_audit = audit
        current.status = "CONTENT_APPROVED" if audit["passed"] else "CONTENT_AUDIT_FAILED"
        await session.commit()
    await _event(workflow_id, episode.id, "content_audit", "PASSED" if audit["passed"] else "FAILED", audit)
    return audit


async def write_episode_script(series_id: str, episode_number: int, content_data: dict[str, Any], audit_findings: list[dict] | None = None, workflow_id: str = "") -> dict[str, Any]:
    _, episode = await load_episode(series_id, episode_number)
    llm = OllamaGateway()
    try:
        graph = create_script_graph(llm)
        state = await graph.ainvoke({
            "episode": episode.spec,
            "content": content_data,
            "audit": {"findings": audit_findings or []},
            "revisions": 0,
        })
        data = state["script"]
        audit = state["audit"]
    finally:
        await llm.close()
    episode_dir = _episode_workspace(series_id, episode_number)
    (episode_dir / "episode_script.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    (episode_dir / "script_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    async with SessionLocal() as session:
        current = await session.get(Episode, episode.id)
        current.script = data
        current.script_audit = audit
        current.status = "SCRIPT_APPROVED" if audit.get("passed") else "SCRIPT_REVIEW_REQUIRED"
        await session.commit()
    await _event(workflow_id or f"episode-{episode.id}", episode.id, "script_graph", "PASSED" if audit.get("passed") else "FAILED", {"revision_count": state.get("revisions", 0), "score": audit.get("score"), "severity": audit.get("severity"), "summary": audit.get("summary")})
    return {"script": data, "audit": audit, "revisions": state.get("revisions", 0)}


async def audit_episode_script(series_id: str, episode_number: int, content_data: dict[str, Any], script_data: dict[str, Any], workflow_id: str) -> dict[str, Any]:
    _, episode = await load_episode(series_id, episode_number)
    llm = OllamaGateway()
    try:
        result = await LessonWriter(llm).audit_script(
            episode.spec,
            EpisodeContent.model_validate(content_data),
            EpisodeScript.model_validate(script_data),
        )
        audit = result.model_dump(mode="json")
    finally:
        await llm.close()
    (_episode_workspace(series_id, episode_number) / "script_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    async with SessionLocal() as session:
        current = await session.get(Episode, episode.id)
        current.script_audit = audit
        current.status = "SCRIPT_APPROVED" if audit["passed"] else "SCRIPT_AUDIT_FAILED"
        await session.commit()
    await _event(workflow_id, episode.id, "script_audit", "PASSED" if audit["passed"] else "FAILED", audit)
    return audit


async def has_voiceover(series_id: str, episode_number: int) -> dict[str, Any]:
    _, episode = await load_episode(series_id, episode_number)
    expected = settings.workspace_dir / "voiceovers" / f"{episode.id}.wav"
    return {"exists": expected.is_file(), "path": str(expected) if expected.is_file() else None}


async def render_episode(series_id: str, episode_number: int, script_data: dict[str, Any], workflow_id: str, narration_mode: str = "auto") -> dict[str, Any]:
    from app.media.renderer import VideoRenderer

    series, episode = await load_episode(series_id, episode_number)
    renderer = VideoRenderer()
    result = await asyncio.to_thread(
        renderer.render,
        series_id,
        episode.id,
        episode_number,
        episode.title,
        script_data,
        narration_mode,
        series.channel_name,
    )
    async with SessionLocal() as session:
        current = await session.get(Episode, episode.id)
        current.video_path = result["video_path"]
        current.thumbnail_path = result["thumbnail_path"]
        current.subtitle_path = result["subtitle_path"]
        current.status = "VIDEO_RENDERED"
        await session.commit()
    await _event(workflow_id, episode.id, "video_render", "COMPLETED", result)
    return result


async def audit_video(series_id: str, episode_number: int, render_result: dict[str, Any], workflow_id: str) -> dict[str, Any]:
    from app.media.qa import VideoAuditor

    _, episode = await load_episode(series_id, episode_number)
    auditor = VideoAuditor()
    report = await auditor.audit(render_result["video_path"], episode.title, render_result.get("subtitle_path"))
    async with SessionLocal() as session:
        current = await session.get(Episode, episode.id)
        current.video_qa = report
        current.status = "AWAITING_HUMAN_APPROVAL" if report.get("passed") else "VIDEO_QA_FAILED"
        await session.commit()
    await _event(workflow_id, episode.id, "video_qa", "PASSED" if report.get("passed") else "FAILED", report)
    return report


async def update_episode_status(series_id: str, episode_number: int, status: str, detail: dict | None = None) -> dict[str, Any]:
    _, episode = await load_episode(series_id, episode_number)
    async with SessionLocal() as session:
        current = await session.get(Episode, episode.id)
        current.status = status
        if detail and detail.get("workflow_id"):
            current.active_workflow_id = str(detail["workflow_id"])
        await session.commit()
    await _event((detail or {}).get("workflow_id") or f"episode-{episode.id}", episode.id, "episode_status", status, detail or {})
    return {"episode_id": episode.id, "status": status, "detail": detail or {}}


async def set_series_status(series_id: str, status: str, detail: dict | None = None) -> dict[str, Any]:
    async with SessionLocal() as session:
        record = await session.get(Series, series_id)
        if record is not None:
            record.status = status
            await session.commit()
    await _event(series_id, series_id, "series_status", status, detail or {})
    return {"series_id": series_id, "status": status}
