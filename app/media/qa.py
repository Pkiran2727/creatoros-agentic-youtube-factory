from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from app.config import get_settings
from app.services.ollama_gateway import OllamaGateway


class FrameAudit(BaseModel):
    okay: bool
    score: int = Field(ge=0, le=100)
    issues: list[str] = Field(default_factory=list)
    visible_text_quality: str = "unknown"


def _run(command: list[str], timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=True)


class VideoAuditor:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.llm = OllamaGateway()

    async def audit(self, video_path: str, episode_title: str, subtitle_path: str | None = None) -> dict[str, Any]:
        try:
            return await self._audit_impl(video_path, episode_title, subtitle_path)
        finally:
            await self.llm.close()

    async def _audit_impl(self, video_path: str, episode_title: str, subtitle_path: str | None = None) -> dict[str, Any]:
        path = Path(video_path)
        if not path.is_file():
            raise FileNotFoundError(path)
        probe = _run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
        metadata = json.loads(probe.stdout)
        streams = metadata.get("streams", [])
        video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
        audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
        duration = float(metadata.get("format", {}).get("duration", 0))
        checks: list[dict[str, Any]] = []
        checks.append({"name": "video_stream", "passed": video_stream is not None})
        checks.append({"name": "audio_stream", "passed": audio_stream is not None})
        checks.append({"name": "minimum_duration", "passed": duration >= self.settings.video_min_seconds, "actual_seconds": duration, "minimum_seconds": self.settings.video_min_seconds})
        if video_stream:
            width, height = int(video_stream.get("width", 0)), int(video_stream.get("height", 0))
            checks.append({"name": "resolution", "passed": width >= 1280 and height >= 720, "width": width, "height": height})
            video_duration = float(video_stream.get("duration", duration) or duration)
        else:
            width = height = 0
            video_duration = 0.0

        if audio_stream:
            audio_duration = float(audio_stream.get("duration", duration) or duration)
            sync_delta = abs(video_duration - audio_duration)
            checks.append({"name": "audio_video_duration_alignment", "passed": sync_delta <= 2.5, "delta_seconds": round(sync_delta, 3)})
        else:
            audio_duration = 0.0

        if subtitle_path:
            subtitle = Path(subtitle_path)
            subtitle_text = subtitle.read_text(encoding="utf-8", errors="replace") if subtitle.is_file() else ""
            cues = re.findall(r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})", subtitle_text)
            valid_cues = bool(cues) and all(self._srt_seconds(end) > self._srt_seconds(start) for start, end in cues)
            final_cue = self._srt_seconds(cues[-1][1]) if cues else 0.0
            checks.append({"name": "subtitle_file_and_timing", "passed": valid_cues and final_cue <= duration + 2, "cue_count": len(cues), "last_cue_seconds": final_cue})

        frame_reports: list[dict[str, Any]] = []
        if video_stream and duration > 0:
            sample_count = max(1, min(self.settings.video_sample_frames, int(duration // 10) or 1))
            with tempfile.TemporaryDirectory(prefix="creator-qa-") as tmp:
                for index in range(sample_count):
                    at = max(0.1, duration * (index + 1) / (sample_count + 1))
                    frame_path = Path(tmp) / f"frame_{index + 1}.jpg"
                    _run(["ffmpeg", "-y", "-ss", f"{at:.2f}", "-i", str(path), "-frames:v", "1", "-q:v", "4", str(frame_path)])
                    try:
                        audit = await self.llm.inspect_image(
                            frame_path,
                            f"Review this frame from an educational video titled '{episode_title}'. "
                            "Check if text is legible, layout is unclipped, slide is coherent and professional, "
                            "and no rendering corruption is visible. Do not judge unseen content.",
                            FrameAudit,
                        )
                        frame_reports.append({"timestamp_seconds": round(at, 2), **audit.model_dump()})
                    except Exception as exc:
                        frame_reports.append({"timestamp_seconds": round(at, 2), "okay": False, "score": 0, "issues": [f"VLM review failed: {type(exc).__name__}: {exc}"]})

        vlm_ok = bool(frame_reports) and all(frame.get("okay") and frame.get("score", 0) >= 65 for frame in frame_reports)
        checks.append({"name": "sampled_frame_vlm_review", "passed": vlm_ok, "frames_reviewed": len(frame_reports)})
        # Audio silence is measured. It is a warning rather than an automatic failure because pauses may be intentional.
        silence_text = ""
        if audio_stream:
            try:
                silence = subprocess.run(
                    ["ffmpeg", "-i", str(path), "-af", "silencedetect=noise=-50dB:d=8", "-f", "null", "-"],
                    capture_output=True, text=True, timeout=180,
                )
                silence_text = silence.stderr[-8000:]
            except Exception as exc:
                silence_text = f"silence analysis unavailable: {exc}"
        silence_events = len(re.findall(r"silence_start", silence_text))
        try:
            black = subprocess.run(
                ["ffmpeg", "-i", str(path), "-vf", "blackdetect=d=2:pix_th=0.10", "-an", "-f", "null", "-"],
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            black_events = len(re.findall(r"black_start:", black.stderr))
            checks.append({"name": "extended_black_frames", "passed": black.returncode == 0 and black_events == 0, "events": black_events, "available": black.returncode == 0})
        except Exception as exc:
            checks.append({"name": "extended_black_frames", "passed": False, "available": False, "detail": type(exc).__name__})
        passed = all(item["passed"] for item in checks)
        report = {
            "passed": passed,
            "episode_title": episode_title,
            "video_path": str(path),
            "duration_seconds": duration,
            "resolution": {"width": width, "height": height},
            "checks": checks,
            "sampled_frames": frame_reports,
            "audio_silence_events_over_8s": silence_events,
            "audio_duration_seconds": audio_duration,
            "audio_analysis_note": "Silence is reported for human review; it is not automatically rejected.",
        }
        return report

    @staticmethod
    def _srt_seconds(value: str) -> float:
        hours, minutes, seconds = value.replace(",", ".").split(":")
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
