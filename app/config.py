from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "local"
    app_name: str = "YouTube AI Content Factory"
    log_level: str = "INFO"
    api_bearer_token: str = ""
    api_approver_id: str = "Channel owner"
    api_series_requests_per_minute: int = Field(default=3, ge=1, le=1000)
    api_episode_requests_per_minute: int = Field(default=10, ge=1, le=1000)
    api_uploads_per_minute: int = Field(default=3, ge=1, le=1000)
    api_publish_requests_per_minute: int = Field(default=5, ge=1, le=1000)

    database_url: str = "postgresql+asyncpg://creator_factory:creator_factory@localhost:5432/creator_factory"

    ollama_base_url: str = "http://localhost:11434"
    ollama_text_model: str = "qwen3.5:4b"
    ollama_vision_model: str = "qwen3.5:4b"
    ollama_audit_model: str = ""
    ollama_num_ctx: int = 8192
    ollama_num_threads: int = 4
    ollama_num_predict: int = 4096
    ollama_temperature: float = 0.2
    ollama_keep_alive: str = "5m"
    ollama_request_timeout_seconds: int = 900
    ollama_max_concurrent_requests: int = 1

    searxng_url: str = ""
    search_results_per_query: int = 8
    research_fetch_pages: int = 4
    research_allowed_domains: str = ""

    temporal_address: str = "localhost:7233"
    temporal_namespace: str = "default"
    temporal_task_queue: str = "creator-factory"
    workflow_outbox_max_pending: int = Field(default=50, ge=1, le=100_000)

    workspace_dir: Path = Path("./workspace")
    media_output_dir: Path = Path("./workspace/output")
    voice_mode: str = "piper"
    piper_executable: str = "piper"
    piper_voice_model: str = "/data/voices/en_US-lessac-medium.onnx"
    piper_voice_config: str = ""
    espeak_voice: str = "en-us"
    espeak_speed: int = 155
    video_width: int = 1280
    video_height: int = 720
    video_fps: int = 25
    video_sample_frames: int = 4
    video_min_seconds: int = 60

    youtube_client_secrets_file: str = "/run/secrets/youtube_client_secret.json"
    youtube_token_file: str = "./data/credentials/youtube_token.json"
    youtube_category_id: str = "27"
    youtube_default_privacy: str = "private"
    publish_time: str = "18:00"
    publish_timezone: str = "Asia/Kolkata"
    publish_days: str = "Tue,Fri"

    langsmith_api_key: str = ""
    langsmith_tracing: bool = False
    langsmith_project: str = "youtube-ai-content-factory"

    @field_validator("workspace_dir", "media_output_dir", mode="before")
    @classmethod
    def expand_paths(cls, value: str | Path) -> Path:
        return Path(value).expanduser()

    @property
    def allowed_domains(self) -> set[str]:
        return {d.strip().lower() for d in self.research_allowed_domains.split(",") if d.strip()}

    @property
    def publish_day_tokens(self) -> list[str]:
        return [d.strip().title()[:3] for d in self.publish_days.split(",") if d.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.workspace_dir.mkdir(parents=True, exist_ok=True)
    settings.media_output_dir.mkdir(parents=True, exist_ok=True)
    return settings
