from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator, model_validator


class EpisodeSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    episode_number: int = Field(ge=1, le=10)
    title: str = Field(min_length=8, max_length=110)
    learning_outcome: str = Field(min_length=20, max_length=500)
    prerequisites: list[str] = Field(default_factory=list, max_length=8)
    key_concepts: list[str] = Field(min_length=2, max_length=10)
    practical_demo: str = Field(min_length=20, max_length=500)
    differentiation_note: str = Field(min_length=20, max_length=400)
    estimated_minutes: int = Field(default=8, ge=3, le=30)


class TopicAnalysis(BaseModel):
    topic_definition: str = Field(min_length=30, max_length=700)
    audience_prerequisites: list[str] = Field(default_factory=list, max_length=10)
    subdomains: list[str] = Field(min_length=5, max_length=15)
    progression_strategy: list[str] = Field(min_length=5, max_length=10)
    likely_confusion_points: list[str] = Field(default_factory=list, max_length=10)
    practical_project: str = Field(min_length=30, max_length=500)
    research_questions: list[str] = Field(min_length=5, max_length=15)


class SeriesPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_title: str = Field(min_length=8, max_length=120)
    series_description: str = Field(min_length=80, max_length=1500)
    target_audience: str = Field(min_length=10, max_length=300)
    project_thread: str = Field(min_length=20, max_length=500)
    technical_version_policy: str = Field(min_length=20, max_length=400)
    episodes: list[EpisodeSpec] = Field(min_length=10, max_length=10)

    @model_validator(mode="after")
    def validate_distinct_episodes(self) -> SeriesPlan:
        numbers = [episode.episode_number for episode in self.episodes]
        if sorted(numbers) != list(range(1, 11)):
            raise ValueError("Exactly ten episodes numbered 1 through 10 are required")
        normalized_titles = [" ".join(ep.title.lower().split()) for ep in self.episodes]
        if len(set(normalized_titles)) != 10:
            raise ValueError("Episode titles must be unique")
        outcomes = [" ".join(ep.learning_outcome.lower().split()) for ep in self.episodes]
        if len(set(outcomes)) != 10:
            raise ValueError("Each episode must have a distinct learning outcome")
        return self


class SeriesCreateRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=240)
    video_count: Literal[10] = 10
    channel_name: str = Field(default="ItsPrasanna", min_length=1, max_length=120)
    audience_level: str = Field(default="Beginner to intermediate developers", min_length=1, max_length=240)
    language: str = Field(default="English", min_length=2, max_length=40)
    style: str = Field(default="Clear, concise, practical technical teaching with working Python examples", min_length=1, max_length=3000)
    project_context: str = Field(default="Use one evolving practical project across the series", min_length=1, max_length=2000)
    narration_mode: Literal["auto", "manual", "piper", "espeak"] = "auto"
    reference_urls: list[Annotated[AnyHttpUrl, Field(max_length=2048)]] = Field(default_factory=list, max_length=20)

    @field_validator("reference_urls")
    @classmethod
    def reject_reference_credentials(cls, urls: list[AnyHttpUrl]) -> list[AnyHttpUrl]:
        for url in urls:
            if url.username or url.password:
                raise ValueError("Reference URLs must not contain credentials")
        return urls


class EpisodeContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    episode_title: str
    learning_objectives: list[str] = Field(min_length=3, max_length=8)
    key_explanation: list[str] = Field(min_length=4, max_length=12)
    sections: list[dict] = Field(min_length=3, max_length=10)
    code_examples: list[dict] = Field(default_factory=list, max_length=8)
    misconceptions: list[str] = Field(default_factory=list, max_length=8)
    recap: list[str] = Field(min_length=3, max_length=8)
    source_ids_used: list[str] = Field(default_factory=list)


class AuditResult(BaseModel):
    passed: bool
    score: int = Field(ge=0, le=100)
    severity: Literal["none", "minor", "major", "critical"]
    findings: list[dict] = Field(default_factory=list)
    summary: str


class ScriptScene(BaseModel):
    scene_title: str = Field(min_length=2, max_length=90)
    narration: str = Field(min_length=30, max_length=3000)
    bullets: list[str] = Field(default_factory=list, max_length=5)
    visual_note: str = Field(default="Clean educational slide")
    visual_type: Literal["concept", "code", "comparison", "diagram", "title"] = "concept"
    code_snippet: str | None = Field(default=None, max_length=2500)


class EpisodeScript(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    hook: str = Field(min_length=40, max_length=1000)
    scenes: list[ScriptScene] = Field(min_length=5, max_length=18)
    final_call_to_action: str = Field(min_length=20, max_length=500)
    estimated_duration_minutes: int = Field(ge=3, le=30)
    thumbnail_concept: str
    description: str
    tags: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("tags")
    @classmethod
    def trim_tags(cls, values: list[str]) -> list[str]:
        return [v.strip()[:30] for v in values if v.strip()]


class ApprovalRequest(BaseModel):
    approved_by: str = Field(min_length=2, max_length=100)
    notes: str = Field(default="", max_length=1000)
    confirm_public_schedule: bool


class PlanReviewRequest(BaseModel):
    approved_by: str = Field(min_length=2, max_length=100)
    notes: str = Field(min_length=1, max_length=1000)
    confirm_plan_with_audit_warnings: bool


class PublishRetryRequest(BaseModel):
    confirm_resume: bool


class WorkflowStarted(BaseModel):
    workflow_id: str
    run_id: str | None = None
    status: str


class EpisodeStatusResponse(BaseModel):
    id: str
    series_id: str
    episode_number: int
    title: str
    status: str
    video_path: str | None = None
    youtube_video_id: str | None = None
    created_at: datetime
