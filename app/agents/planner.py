from app.agents.prompts import SERIES_AUDIT_SYSTEM, SERIES_SYSTEM
from app.schemas import AuditResult, SeriesPlan
from app.services.ollama_gateway import OllamaGateway


class SeriesPlanner:
    def __init__(self, llm: OllamaGateway) -> None:
        self.llm = llm

    async def create_plan(self, request: dict, analysis: dict | None = None) -> SeriesPlan:
        prompt = f"""Create exactly ten episodes for this request.
TOPIC: {request['topic']}
CHANNEL: {request.get('channel_name', 'ItsPrasanna')}
AUDIENCE: {request.get('audience_level', 'Beginner to intermediate developers')}
LANGUAGE: {request.get('language', 'English')}
STYLE: {request.get('style', 'Clear and practical')}
PROJECT THREAD: {request.get('project_context', 'One cumulative practical project')}
DOMAIN ANALYSIS: {analysis or {}}

Requirements:
- Number episodes exactly 1 through 10.
- Every episode must have a distinct learning outcome and demo.
- Progress from fundamentals to practical implementation to production concerns.
- Avoid overlap; explicitly say how each episode differs from nearby episodes.
- Include prerequisites, 2–10 key concepts and realistic duration.
- If this is a software topic, use Python-first examples unless the topic requires otherwise.
- Include a policy for verifying current library/API versions before scripting.
- Do not include a factual claim about recent API behavior unless it is to be researched later.
"""
        return await self.llm.generate_json(system=SERIES_SYSTEM, prompt=prompt, schema=SeriesPlan, temperature=0.25, purpose="series_curriculum_draft")

    async def revise_plan(self, request: dict, plan: SeriesPlan, audit: AuditResult, analysis: dict) -> SeriesPlan:
        prompt = f"""Revise the full ten-episode curriculum.
Request: {request}
Domain analysis: {analysis}
Current plan: {plan.model_dump_json(indent=2)}
Audit findings: {audit.model_dump_json(indent=2)}

Preserve sound material, fix every major/critical issue, remove overlap, and retain ten distinct
episodes numbered 1–10. Return a complete valid plan. Do not make new unsupported API claims."""
        return await self.llm.generate_json(
            system="You are a senior curriculum reviser. Correct an audited series plan and return only the requested structured object.",
            prompt=prompt,
            schema=SeriesPlan,
            temperature=0.1,
            purpose="series_curriculum_revision",
        )

    async def audit_plan(self, request: dict, plan: SeriesPlan) -> AuditResult:
        prompt = f"Request: {request['topic']}\nAudience: {request.get('audience_level')}\n\nPlan:\n{plan.model_dump_json(indent=2)}\n\nAudit all ten episodes for overlap, prerequisite order, feasibility, distinct outcomes and practical demos."
        result = await self.llm.generate_json(
            system=SERIES_AUDIT_SYSTEM,
            prompt=prompt,
            schema=AuditResult,
            model=self.llm.settings.ollama_audit_model or None,
            temperature=0,
            purpose="series_curriculum_audit",
        )
        # Deterministic duplicate detection is an additional gate, not replaced by LLM opinion.
        titles = [ep.title.casefold().strip() for ep in plan.episodes]
        outcomes = [ep.learning_outcome.casefold().strip() for ep in plan.episodes]
        if len(set(titles)) != 10 or len(set(outcomes)) != 10:
            result.passed = False
            result.severity = "critical"
            result.findings.append({"severity": "critical", "issue": "Duplicate episode title or learning outcome", "fix": "Regenerate the plan with distinct outcomes."})
            result.summary += " Deterministic duplicate check failed."
        return result
