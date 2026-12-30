from __future__ import annotations

import json
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from app.config import get_settings


class RenderError(RuntimeError):
    pass


def _run(command: list[str], *, input_text: str | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        input=input_text,
        text=input_text is not None,
        capture_output=True,
        timeout=timeout,
        check=True,
    )


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _timestamp(seconds: float) -> str:
    milliseconds = int(round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, ms = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


class VideoRenderer:
    def __init__(self) -> None:
        self.settings = get_settings()

    def render(
        self,
        series_id: str,
        episode_id: str,
        number: int,
        title: str,
        script: dict[str, Any],
        narration_mode: str = "auto",
        channel_name: str = "Creator Factory",
    ) -> dict[str, Any]:
        output_dir = self.settings.media_output_dir / series_id / f"episode_{number:02d}"
        output_dir.mkdir(parents=True, exist_ok=True)
        scene_dir = output_dir / "scenes"
        scene_dir.mkdir(exist_ok=True)
        voice_dir = output_dir / "voice"
        voice_dir.mkdir(exist_ok=True)

        scenes = script.get("scenes", [])
        if not scenes:
            raise RenderError("Script has no scenes")

        image_paths: list[Path] = []
        narration_paths: list[Path] = []
        scene_durations: list[float] = []
        captions: list[str] = []
        manual_voice = self.settings.workspace_dir / "voiceovers" / f"{episode_id}.wav"
        requested_voice_mode = narration_mode or "auto"
        effective_voice_mode = self.settings.voice_mode if requested_voice_mode == "auto" else requested_voice_mode
        use_manual = manual_voice.is_file() and requested_voice_mode in {"auto", "manual", "both"}
        if requested_voice_mode == "manual" and not use_manual:
            raise RenderError(f"Manual narration requested. Upload a WAV file to {manual_voice} first.")

        for index, scene in enumerate(scenes, start=1):
            scene_title = str(scene.get("scene_title", f"Scene {index}"))
            bullets = [str(x) for x in scene.get("bullets", [])]
            narration = str(scene.get("narration", "")).strip()
            if not narration:
                raise RenderError(f"Scene {index} has no narration")
            image_path = scene_dir / f"scene_{index:02d}.png"
            code_snippet = str(scene.get("code_snippet") or "")
            visual_type = str(scene.get("visual_type") or "concept")
            visual_note = str(scene.get("visual_note") or "")
            self._draw_scene(image_path, channel_name, number, scene_title, bullets, index, len(scenes), code_snippet, visual_type, visual_note)
            image_paths.append(image_path)
            captions.append(narration)
            if not use_manual:
                audio_path = voice_dir / f"scene_{index:02d}.wav"
                self._synthesize(narration, audio_path, effective_voice_mode)
                narration_paths.append(audio_path)
                with wave.open(str(audio_path), "rb") as audio:
                    scene_durations.append(audio.getnframes() / float(audio.getframerate()))

        narration_path = output_dir / "narration.wav"
        if use_manual:
            shutil.copy2(manual_voice, narration_path)
            total_duration = self._probe_duration(narration_path)
            word_counts = [max(1, len(text.split())) for text in captions]
            word_total = sum(word_counts)
            scene_durations = [total_duration * count / word_total for count in word_counts]
            self._write_srt(output_dir / "captions.srt", captions, scene_durations)
        else:
            audio_list = output_dir / "audio_concat.txt"
            audio_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in narration_paths), encoding="utf-8")
            _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(audio_list), "-c:a", "pcm_s16le", str(narration_path)])
            self._write_srt(output_dir / "captions.srt", captions, scene_durations)

        visual_list = output_dir / "visual_concat.txt"
        lines: list[str] = []
        for image_path, duration in zip(image_paths, scene_durations, strict=True):
            lines.append(f"file '{image_path.as_posix()}'")
            lines.append(f"duration {max(0.5, duration):.3f}")
        lines.append(f"file '{image_paths[-1].as_posix()}'")
        visual_list.write_text("\n".join(lines) + "\n", encoding="utf-8")

        video_path = output_dir / "final_video.mp4"
        _run([
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(visual_list),
            "-i", str(narration_path),
            "-vf", f"scale={self.settings.video_width}:{self.settings.video_height}:force_original_aspect_ratio=decrease,pad={self.settings.video_width}:{self.settings.video_height}:(ow-iw)/2:(oh-ih)/2",
            "-r", str(self.settings.video_fps),
            "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(video_path),
        ], timeout=1800)

        thumbnail_path = output_dir / "thumbnail.png"
        self._draw_thumbnail(thumbnail_path, title, number, script.get("thumbnail_concept", "Practical walkthrough"), channel_name)
        metadata = {
            "video_path": str(video_path),
            "thumbnail_path": str(thumbnail_path),
            "subtitle_path": str(output_dir / "captions.srt"),
            "narration_path": str(narration_path),
            "voice_source": "manual" if use_manual else effective_voice_mode,
            "scene_count": len(scenes),
            "duration_seconds": self._probe_duration(video_path),
        }
        (output_dir / "render_manifest.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata

    def _synthesize(self, text: str, output: Path, mode: str) -> None:
        if mode == "piper":
            model = Path(self.settings.piper_voice_model)
            if not model.is_file():
                raise RenderError("Piper selected but PIPER_VOICE_MODEL does not point to an ONNX voice file")
            _run([self.settings.piper_executable, "--model", str(model), "--output_file", str(output)], input_text=text, timeout=300)
            return
        # eSpeak NG is an offline fallback. For channel-quality narration, use the manual voiceover path or Piper.
        executable = shutil.which("espeak-ng")
        if not executable:
            raise RenderError("espeak-ng is not installed in the media container")
        _run([executable, "-v", self.settings.espeak_voice, "-s", str(self.settings.espeak_speed), "-w", str(output), text], timeout=300)

    def _draw_scene(
        self,
        path: Path,
        channel_name: str,
        number: int,
        heading: str,
        bullets: list[str],
        index: int,
        total: int,
        code_snippet: str = "",
        visual_type: str = "concept",
        visual_note: str = "",
    ) -> None:
        width, height = self.settings.video_width, self.settings.video_height
        image = Image.new("RGB", (width, height), (15, 23, 42))
        draw = ImageDraw.Draw(image)
        margin = 82
        draw.rounded_rectangle((margin, 62, width - margin, height - 62), radius=30, fill=(24, 36, 62), outline=(66, 91, 132), width=2)
        draw.text((margin + 42, 100), f"{channel_name[:42]}  /  EPISODE {number:02d}", font=_font(22, True), fill=(116, 190, 255))
        badge = visual_type.replace("_", " ").upper()[:20]
        draw.text((width - margin - 230, 102), badge, font=_font(18, True), fill=(94, 234, 212))
        title_font = _font(42, True)
        y = 180
        for line in _wrap(draw, heading, title_font, width - 2 * (margin + 48))[:2]:
            draw.text((margin + 42, y), line, font=title_font, fill=(248, 250, 252))
            y += 58
        y += 35
        bullet_font = _font(27)
        if code_snippet:
            code_box_top = y
            code_box_bottom = min(height - 190, code_box_top + 300)
            draw.rounded_rectangle((margin + 42, code_box_top, width - margin - 42, code_box_bottom), radius=16, fill=(8, 15, 28), outline=(55, 75, 105), width=2)
            code_font = _font(18)
            code_lines = code_snippet.splitlines()[:12]
            code_y = code_box_top + 18
            for code_line in code_lines:
                draw.text((margin + 64, code_y), code_line[:105], font=code_font, fill=(190, 220, 245))
                code_y += 22
            y = code_box_bottom + 18
        elif visual_note:
            note_lines = _wrap(draw, visual_note, _font(24), width - 2 * (margin + 90))[:3]
            for note_line in note_lines:
                draw.text((margin + 48, y), note_line, font=_font(24), fill=(165, 202, 236))
                y += 34
            y += 20
        special_layout = False
        if not code_snippet and visual_type == "comparison" and len(bullets) >= 2:
            special_layout = True
            gap = 24
            card_w = (width - 2 * (margin + 42) - gap) // 2
            card_top, card_bottom = y, height - 190
            for side, items in enumerate((bullets[:3], bullets[3:6])):
                left = margin + 42 + side * (card_w + gap)
                draw.rounded_rectangle((left, card_top, left + card_w, card_bottom), radius=18, fill=(8, 15, 28), outline=(55, 75, 105), width=2)
                draw.text((left + 24, card_top + 20), "A" if side == 0 else "B", font=_font(25, True), fill=(56, 189, 248))
                item_y = card_top + 68
                for bullet in items:
                    for line in _wrap(draw, bullet, bullet_font, card_w - 52)[:2]:
                        draw.text((left + 24, item_y), line, font=bullet_font, fill=(219, 234, 254))
                        item_y += 38
                    item_y += 18
        elif not code_snippet and visual_type == "diagram" and len(bullets) >= 2:
            special_layout = True
            nodes = bullets[:4]
            node_gap = 18
            node_w = (width - 2 * (margin + 42) - node_gap * (len(nodes) - 1)) // len(nodes)
            node_y = y + 55
            node_h = 120
            for node_index, bullet in enumerate(nodes):
                left = margin + 42 + node_index * (node_w + node_gap)
                draw.rounded_rectangle((left, node_y, left + node_w, node_y + node_h), radius=16, fill=(8, 15, 28), outline=(56, 189, 248), width=2)
                node_lines = _wrap(draw, bullet, _font(22, True), node_w - 28)[:3]
                line_y = node_y + 28
                for line in node_lines:
                    bbox = draw.textbbox((0, 0), line, font=_font(22, True))
                    draw.text((left + (node_w - bbox[2]) // 2, line_y), line, font=_font(22, True), fill=(219, 234, 254))
                    line_y += 30
                if node_index < len(nodes) - 1:
                    draw.line((left + node_w + 3, node_y + node_h // 2, left + node_w + node_gap - 3, node_y + node_h // 2), fill=(56, 189, 248), width=4)
        if not special_layout:
            for bullet in bullets[:5]:
                if y > height - 220:
                    break
                lines = _wrap(draw, bullet, bullet_font, width - 2 * (margin + 110))[:2]
                draw.ellipse((margin + 48, y + 9, margin + 62, y + 23), fill=(56, 189, 248))
                for line in lines:
                    draw.text((margin + 88, y), line, font=bullet_font, fill=(219, 234, 254))
                    y += 40
                y += 20
        draw.line((margin + 42, height - 145, width - margin - 42, height - 145), fill=(66, 91, 132), width=2)
        draw.text((margin + 42, height - 122), channel_name[:90], font=_font(18), fill=(148, 163, 184))
        progress_x = margin + 42
        progress_w = width - 2 * (margin + 42)
        draw.rounded_rectangle((progress_x, height - 82, progress_x + progress_w, height - 72), radius=5, fill=(51, 65, 85))
        draw.rounded_rectangle((progress_x, height - 82, progress_x + int(progress_w * index / total), height - 72), radius=5, fill=(56, 189, 248))
        image.save(path, format="PNG", optimize=True)

    def _draw_thumbnail(self, path: Path, title: str, number: int, concept: str, channel_name: str = "Creator Factory") -> None:
        width, height = 1280, 720
        image = Image.new("RGB", (width, height), (12, 18, 35))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((50, 50, width - 50, height - 50), radius=34, fill=(24, 36, 62), outline=(56, 189, 248), width=4)
        draw.text((100, 100), f"{channel_name[:35]}  •  VIDEO {number:02d}/10", font=_font(28, True), fill=(56, 189, 248))
        y = 225
        for line in _wrap(draw, title, _font(66, True), width - 200)[:3]:
            draw.text((100, y), line, font=_font(66, True), fill=(255, 255, 255))
            y += 82
        draw.text((100, 590), concept[:100], font=_font(25), fill=(203, 213, 225))
        image.save(path, format="PNG", optimize=True)

    def _write_srt(self, path: Path, captions: list[str], durations: list[float]) -> None:
        current = 0.0
        blocks: list[str] = []
        for _index, (caption, duration) in enumerate(zip(captions, durations, strict=True), start=1):
            start, end = current, current + max(0.5, duration)
            # Split long scene narration into readable two-line subtitle blocks.
            words = caption.split()
            chunks = [" ".join(words[i:i + 14]) for i in range(0, len(words), 14)] or [caption]
            chunk_duration = (end - start) / len(chunks)
            for sub_index, chunk in enumerate(chunks):
                sub_start = start + sub_index * chunk_duration
                sub_end = start + (sub_index + 1) * chunk_duration
                blocks.append(f"{len(blocks) + 1}\n{_timestamp(sub_start)} --> {_timestamp(sub_end)}\n{chunk}\n")
            current = end
        path.write_text("\n".join(blocks), encoding="utf-8")

    def _probe_duration(self, path: Path) -> float:
        result = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)])
        data = json.loads(result.stdout)
        return float(data["format"]["duration"])
