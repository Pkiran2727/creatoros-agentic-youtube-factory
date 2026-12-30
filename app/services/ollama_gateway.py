from __future__ import annotations

import asyncio
import base64
import json
import logging
from pathlib import Path
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class OllamaUnavailable(RuntimeError):
    pass


class OllamaGateway:
    """Small, bounded Ollama client; JSON-schema output is validated locally with Pydantic."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._semaphore = asyncio.Semaphore(max(1, self.settings.ollama_max_concurrent_requests))
        self._client = httpx.AsyncClient(
            base_url=self.settings.ollama_base_url.rstrip("/"),
            timeout=httpx.Timeout(self.settings.ollama_request_timeout_seconds),
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _record_usage(self, model: str, purpose: str, response: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        try:
            from app.db import SessionLocal
            from app.models import LLMUsage

            metrics = response or {}
            async with SessionLocal() as session:
                session.add(LLMUsage(
                    model=model,
                    purpose=purpose[:100],
                    prompt_tokens=int(metrics.get("prompt_eval_count", 0) or 0),
                    completion_tokens=int(metrics.get("eval_count", 0) or 0),
                    total_duration_ns=int(metrics.get("total_duration", 0) or 0),
                    success=error is None,
                    error_type=type(error).__name__ if error else "",
                ))
                await session.commit()
        except Exception:
            logger.exception("Could not persist LLM usage telemetry")

    async def health(self) -> dict[str, Any]:
        try:
            response = await self._client.get("/api/tags", timeout=10)
            response.raise_for_status()
            models = response.json().get("models", [])
            names = [item.get("name", "") for item in models]
            def available(model: str) -> bool:
                normalized = model if ":" in model else f"{model}:latest"
                return normalized in names

            return {
                "ok": True,
                "models": names,
                "text_model_available": available(self.settings.ollama_text_model),
                "vision_model_available": available(self.settings.ollama_vision_model),
                "audit_model_available": not self.settings.ollama_audit_model or available(self.settings.ollama_audit_model),
            }
        except httpx.HTTPError as exc:
            return {"ok": False, "error": str(exc)}

    async def generate_json(
        self,
        *,
        system: str,
        prompt: str,
        schema: type[T],
        model: str | None = None,
        temperature: float | None = None,
        max_attempts: int = 2,
        purpose: str = "structured_generation",
    ) -> T:
        model_name = model or self.settings.ollama_text_model
        schema_json = schema.model_json_schema()
        last_error: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "format": schema_json,
                "stream": False,
                "keep_alive": self.settings.ollama_keep_alive,
                "options": {
                    "temperature": self.settings.ollama_temperature if temperature is None else temperature,
                    "num_ctx": self.settings.ollama_num_ctx,
                    "num_thread": self.settings.ollama_num_threads,
                    "num_predict": self.settings.ollama_num_predict,
                },
            }
            async with self._semaphore:
                try:
                    response = await self._client.post("/api/chat", json=payload)
                    if response.status_code == 500:
                        fallback_payload = {
                            **payload,
                            "format": "json",
                            "messages": [
                                {"role": "system", "content": f"{system}\n\nReturn ONLY valid JSON matching this JSON schema:\n{json.dumps(schema_json)}"},
                                {"role": "user", "content": prompt},
                            ],
                        }
                        response = await self._client.post("/api/chat", json=fallback_payload)
                    response.raise_for_status()
                    response_data = response.json()
                    content = response_data.get("message", {}).get("content", "")
                    if not content:
                        raise ValueError("Ollama returned an empty message")
                    try:
                        parsed = schema.model_validate_json(content)
                        await self._record_usage(model_name, purpose, response_data)
                        return parsed
                    except ValidationError:
                        # One narrow repair attempt: ask the model to correct only the JSON shape.
                        repair_payload = {
                            "model": model_name,
                            "messages": [
                                {"role": "system", "content": "Return only valid JSON matching the supplied JSON schema."},
                                {"role": "user", "content": f"Schema:\n{json.dumps(schema_json)}\n\nInvalid output:\n{content}\n\nCorrect it without adding unsupported facts."},
                            ],
                            "format": schema_json,
                            "stream": False,
                            "keep_alive": self.settings.ollama_keep_alive,
                            "options": {"temperature": 0, "num_ctx": self.settings.ollama_num_ctx, "num_thread": self.settings.ollama_num_threads, "num_predict": self.settings.ollama_num_predict},
                        }
                        repaired = await self._client.post("/api/chat", json=repair_payload)
                        if repaired.status_code == 500:
                            repaired = await self._client.post("/api/chat", json={**repair_payload, "format": "json"})
                        repaired.raise_for_status()
                        repaired_data = repaired.json()
                        fixed_content = repaired_data.get("message", {}).get("content", "")
                        parsed = schema.model_validate_json(fixed_content)
                        await self._record_usage(model_name, f"{purpose}_repair", repaired_data)
                        return parsed
                except (httpx.HTTPError, ValueError, ValidationError) as exc:
                    last_error = exc
                    await self._record_usage(model_name, purpose, error=exc)
                    logger.warning("Ollama structured output attempt %s/%s failed: %s", attempt, max_attempts, exc)
                    await asyncio.sleep(min(attempt * 2, 5))
        raise OllamaUnavailable(
            f"Could not obtain valid structured output from model '{model_name}'. "
            f"Check `ollama list`, model compatibility and context settings. Last error: {last_error}"
        )

    async def inspect_image(self, image_path: str | Path, prompt: str, schema: type[T]) -> T:
        path = Path(image_path)
        if not path.is_file():
            raise FileNotFoundError(path)
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        payload = {
            "model": self.settings.ollama_vision_model,
            "messages": [{"role": "user", "content": prompt, "images": [encoded]}],
            "format": schema.model_json_schema(),
            "stream": False,
            "keep_alive": self.settings.ollama_keep_alive,
            "options": {"temperature": 0, "num_ctx": self.settings.ollama_num_ctx, "num_thread": self.settings.ollama_num_threads, "num_predict": 1024},
        }
        async with self._semaphore:
            try:
                response = await self._client.post("/api/chat", json=payload)
                if response.status_code == 500:
                    fallback_payload = {
                        **payload,
                        "format": "json",
                        "messages": [{"role": "user", "content": f"{prompt}\n\nReturn ONLY valid JSON matching this JSON schema:\n{json.dumps(schema.model_json_schema())}", "images": [encoded]}],
                    }
                    response = await self._client.post("/api/chat", json=fallback_payload)
                response.raise_for_status()
                response_data = response.json()
                content = response_data.get("message", {}).get("content", "")
                parsed = schema.model_validate_json(content)
                await self._record_usage(self.settings.ollama_vision_model, "video_frame_vision_audit", response_data)
                return parsed
            except Exception as exc:
                await self._record_usage(self.settings.ollama_vision_model, "video_frame_vision_audit", error=exc)
                raise
