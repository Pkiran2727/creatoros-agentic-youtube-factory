from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.prompts import (
    CONTENT_REVISE_SYSTEM,
    SCRIPT_REVISE_SYSTEM,
    TOPIC_ANALYST_SYSTEM,
)
from app.agents.lesson_writer import LessonWriter
from app.agents.planner import SeriesPlanner
from app.schemas import AuditResult, EpisodeContent, EpisodeScript, SeriesPlan, TopicAnalysis
from app.services.ollama_gateway import OllamaGateway


class SeriesState(TypedDict, total=False):
    request: dict[str, Any]
    analysis: dict[str, Any]
    plan: dict[str, Any]
    audit: dict[str, Any]
    revisions: int


class ContentState(TypedDict, total=False):
    episode: dict[str, Any]
    research: list[dict[str, Any]]
    previous_context: str
    content: dict[str, Any]
    audit: dict[str, Any]
    revisions: int


class ScriptState(TypedDict, total=False):
    episode: dict[str, Any]
    content: dict[str, Any]
    script: dict[str, Any]
    audit: dict[str, Any]
    revisions: int


async def _analyze_topic(state: SeriesState, llm: OllamaGateway) -> dict:
    request = state["request"]
    prompt = f"Topic: {request['topic']}\nAudience: {request.get('audience_level')}\nLanguage: {request.get('language')}\nChannel style: {request.get('style')}\nCreate domain analysis and research questions for a ten-video learning series."
    analysis = await llm.generate_json(system=TOPIC_ANALYST_SYSTEM, prompt=prompt, schema=TopicAnalysis, temperature=0.15, purpose="topic_analysis")
    return {"analysis": analysis.model_dump(mode="json")}


async def _draft_series(state: SeriesState, planner: SeriesPlanner) -> dict:
    plan = await planner.create_plan(state["request"], state["analysis"])
    return {"plan": plan.model_dump(mode="json"), "revisions": state.get("revisions", 0)}


async def _audit_series(state: SeriesState, planner: SeriesPlanner) -> dict:
    result = await planner.audit_plan(state["request"], SeriesPlan.model_validate(state["plan"]))
    return {"audit": result.model_dump(mode="json")}


async def _revise_series(state: SeriesState, planner: SeriesPlanner) -> dict:
    revised = await planner.revise_plan(
        state["request"],
        SeriesPlan.model_validate(state["plan"]),
        AuditResult.model_validate(state["audit"]),
        state.get("analysis", {}),
    )
    return {"plan": revised.model_dump(mode="json"), "revisions": state.get("revisions", 0) + 1}


def _route_series(state: SeriesState) -> str:
    audit = state.get("audit", {})
    if audit.get("passed") or state.get("revisions", 0) >= 2:
        return "done"
    return "revise"


def create_series_graph(llm: OllamaGateway):
    planner = SeriesPlanner(llm)
    builder = StateGraph(SeriesState)
    async def topic_analyst(state: SeriesState) -> dict:
        return await _analyze_topic(state, llm)

    async def curriculum_architect(state: SeriesState) -> dict:
        return await _draft_series(state, planner)

    async def independent_curriculum_auditor(state: SeriesState) -> dict:
        return await _audit_series(state, planner)

    async def curriculum_reviser(state: SeriesState) -> dict:
        return await _revise_series(state, planner)

    builder.add_node("topic_analyst", topic_analyst)
    builder.add_node("curriculum_architect", curriculum_architect)
    builder.add_node("independent_curriculum_auditor", independent_curriculum_auditor)
    builder.add_node("curriculum_reviser", curriculum_reviser)
    builder.add_edge(START, "topic_analyst")
    builder.add_edge("topic_analyst", "curriculum_architect")
    builder.add_edge("curriculum_architect", "independent_curriculum_auditor")
    builder.add_conditional_edges("independent_curriculum_auditor", _route_series, {"revise": "curriculum_reviser", "done": END})
    builder.add_edge("curriculum_reviser", "independent_curriculum_auditor")
    return builder.compile()


async def _draft_content(state: ContentState, writer: LessonWriter) -> dict:
    content = await writer.create_lesson(
        state["episode"],
        state["research"],
        state.get("previous_context", ""),
        state.get("audit", {}).get("findings", []),
    )
    return {"content": content.model_dump(mode="json")}


async def _audit_content(state: ContentState, writer: LessonWriter) -> dict:
    audit = await writer.audit_lesson(
        state["episode"], EpisodeContent.model_validate(state["content"]), state["research"]
    )
    return {"audit": audit.model_dump(mode="json")}


async def _revise_content(state: ContentState, llm: OllamaGateway, writer: LessonWriter) -> dict:
    prompt = (
        f"Episode spec: {state['episode']}\nResearch: {state['research']}\n"
        f"Current lesson: {state['content']}\nAudit findings: {state['audit'].get('findings', [])}\n"
        "Return a complete revised lesson and fix all major or critical findings."
    )
    revised = await llm.generate_json(
        system=CONTENT_REVISE_SYSTEM,
        prompt=prompt,
        schema=EpisodeContent,
        temperature=0.1,
        purpose="lesson_revision",
    )
    return {"content": revised.model_dump(mode="json"), "revisions": state.get("revisions", 0) + 1}


def _route_content(state: ContentState) -> str:
    if state.get("audit", {}).get("passed") or state.get("revisions", 0) >= 2:
        return "done"
    return "revise"


def create_content_graph(llm: OllamaGateway):
    writer = LessonWriter(llm)
    builder = StateGraph(ContentState)
    async def lesson_writer(state: ContentState) -> dict:
        return await _draft_content(state, writer)

    async def independent_content_auditor(state: ContentState) -> dict:
        return await _audit_content(state, writer)

    async def lesson_reviser(state: ContentState) -> dict:
        return await _revise_content(state, llm, writer)

    builder.add_node("lesson_writer", lesson_writer)
    builder.add_node("independent_content_auditor", independent_content_auditor)
    builder.add_node("lesson_reviser", lesson_reviser)
    builder.add_edge(START, "lesson_writer")
    builder.add_edge("lesson_writer", "independent_content_auditor")
    builder.add_conditional_edges("independent_content_auditor", _route_content, {"revise": "lesson_reviser", "done": END})
    builder.add_edge("lesson_reviser", "independent_content_auditor")
    return builder.compile()


async def _draft_script(state: ScriptState, writer: LessonWriter) -> dict:
    script = await writer.create_script(
        state["episode"],
        EpisodeContent.model_validate(state["content"]),
        state.get("audit", {}).get("findings", []),
    )
    return {"script": script.model_dump(mode="json")}


async def _audit_script(state: ScriptState, writer: LessonWriter) -> dict:
    audit = await writer.audit_script(
        state["episode"],
        EpisodeContent.model_validate(state["content"]),
        EpisodeScript.model_validate(state["script"]),
    )
    return {"audit": audit.model_dump(mode="json")}


async def _revise_script(state: ScriptState, llm: OllamaGateway) -> dict:
    prompt = (
        f"Episode spec: {state['episode']}\nApproved lesson: {state['content']}\n"
        f"Current script: {state['script']}\nAudit findings: {state['audit'].get('findings', [])}\n"
        "Return a complete revised spoken script and scene plan."
    )
    revised = await llm.generate_json(system=SCRIPT_REVISE_SYSTEM, prompt=prompt, schema=EpisodeScript, temperature=0.15, purpose="script_revision")
    return {"script": revised.model_dump(mode="json"), "revisions": state.get("revisions", 0) + 1}


def _route_script(state: ScriptState) -> str:
    if state.get("audit", {}).get("passed") or state.get("revisions", 0) >= 2:
        return "done"
    return "revise"


def create_script_graph(llm: OllamaGateway):
    writer = LessonWriter(llm)
    builder = StateGraph(ScriptState)
    async def script_writer(state: ScriptState) -> dict:
        return await _draft_script(state, writer)

    async def independent_script_auditor(state: ScriptState) -> dict:
        return await _audit_script(state, writer)

    async def script_reviser(state: ScriptState) -> dict:
        return await _revise_script(state, llm)

    builder.add_node("script_writer", script_writer)
    builder.add_node("independent_script_auditor", independent_script_auditor)
    builder.add_node("script_reviser", script_reviser)
    builder.add_edge(START, "script_writer")
    builder.add_edge("script_writer", "independent_script_auditor")
    builder.add_conditional_edges("independent_script_auditor", _route_script, {"revise": "script_reviser", "done": END})
    builder.add_edge("script_reviser", "independent_script_auditor")
    return builder.compile()
