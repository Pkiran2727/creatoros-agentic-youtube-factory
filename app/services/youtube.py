from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select, text

from app.config import get_settings

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]


def next_publish_time(now: datetime | None = None, occupied_slots: list[datetime] | None = None) -> datetime:
    settings = get_settings()
    zone = ZoneInfo(settings.publish_timezone)
    local_now = (now or datetime.now(UTC)).astimezone(zone)
    hour, minute = (int(part) for part in settings.publish_time.split(":"))
    desired_time = time(hour=hour, minute=minute)
    day_tokens = set(settings.publish_day_tokens)
    occupied_local = {item.astimezone(zone).replace(second=0, microsecond=0) for item in (occupied_slots or [])}
    for offset in range(0, 45):
        candidate_date = (local_now + timedelta(days=offset)).date()
        candidate = datetime.combine(candidate_date, desired_time, tzinfo=zone)
        if (candidate.strftime("%a")[:3] in day_tokens and candidate > local_now + timedelta(minutes=10)
                and candidate.replace(second=0, microsecond=0) not in occupied_local):
            return candidate.astimezone(UTC)
    raise RuntimeError("Could not calculate a publishing slot from PUBLISH_DAYS and PUBLISH_TIME")


def _load_credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    settings = get_settings()
    token_file = Path(settings.youtube_token_file)
    client_secret_file = Path(settings.youtube_client_secrets_file)
    if not token_file.is_file():
        raise RuntimeError(
            f"YouTube OAuth token not found at {token_file}. Place client credentials in secrets/ "
            "and run the documented youtube_auth.py helper first."
        )
    credentials = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(credentials.to_json(), encoding="utf-8")
    if not credentials.valid:
        raise RuntimeError("YouTube OAuth token is invalid. Re-run the local OAuth helper.")
    if not client_secret_file.exists():
        raise RuntimeError(f"YouTube OAuth client secrets missing at {client_secret_file}")
    return credentials


def _youtube_language_code(language: str) -> str | None:
    common = {
        "arabic": "ar",
        "bengali": "bn",
        "chinese": "zh",
        "english": "en",
        "french": "fr",
        "german": "de",
        "hindi": "hi",
        "italian": "it",
        "japanese": "ja",
        "kannada": "kn",
        "korean": "ko",
        "malayalam": "ml",
        "marathi": "mr",
        "portuguese": "pt",
        "russian": "ru",
        "spanish": "es",
        "tamil": "ta",
        "telugu": "te",
        "urdu": "ur",
    }
    normalized = language.strip().casefold()
    if normalized in common:
        return common[normalized]
    if re.fullmatch(r"[a-zA-Z]{2,3}", language.strip()):
        return language.strip().lower()
    return None


def _upload_sync(video_path: str, title: str, description: str, tags: list[str], episode_id: str, language: str) -> str:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    settings = get_settings()
    credentials = _load_credentials()
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    marker = f"CreatorFactoryEpisodeId: {episode_id}"
    full_description = (description.strip() + "\n\n" + marker).strip()[:4900]
    snippet = {
        "title": title[:100],
        "description": full_description,
        "tags": tags[:20],
        "categoryId": settings.youtube_category_id,
    }
    language_code = _youtube_language_code(language)
    if language_code:
        snippet["defaultLanguage"] = language_code
    body = {
        "snippet": snippet,
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(video_path, mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response["id"]


def _set_assets_sync(video_id: str, thumbnail_path: str | None, subtitle_path: str | None, language: str) -> None:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    youtube = build("youtube", "v3", credentials=_load_credentials(), cache_discovery=False)
    if thumbnail_path and Path(thumbnail_path).is_file():
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(thumbnail_path, mimetype="image/png"),
        ).execute()
    if subtitle_path and Path(subtitle_path).is_file():
        language_code = _youtube_language_code(language) or "en"
        caption_body = {"snippet": {"videoId": video_id, "language": language_code, "name": language[:50], "isDraft": False}}
        existing = youtube.captions().list(part="snippet", videoId=video_id).execute().get("items", [])
        match = next(
            (item for item in existing if item.get("snippet", {}).get("language") == language_code and item.get("snippet", {}).get("name") == language[:50]),
            None,
        )
        media = MediaFileUpload(subtitle_path, mimetype="application/x-subrip")
        if match:
            youtube.captions().update(part="snippet", body={"id": match["id"], **caption_body}, media_body=media).execute()
        else:
            youtube.captions().insert(part="snippet", body=caption_body, media_body=media).execute()


def _schedule_sync(video_id: str, publish_at: datetime) -> None:
    from googleapiclient.discovery import build

    youtube = build("youtube", "v3", credentials=_load_credentials(), cache_discovery=False)
    youtube.videos().update(
        part="status",
        body={
            "id": video_id,
            "status": {
                "privacyStatus": "private",
                "publishAt": publish_at.isoformat().replace("+00:00", "Z"),
                "selfDeclaredMadeForKids": False,
            },
        },
    ).execute()


async def upload_and_schedule_episode(episode_id: str) -> dict:
    from app.db import SessionLocal
    from app.models import Approval, Episode, Series

    async with SessionLocal() as session:
        episode = await session.scalar(select(Episode).where(Episode.id == episode_id).with_for_update())
        if episode is None:
            raise ValueError("Episode not found")
        resume_existing = bool(episode.youtube_video_id)
        if resume_existing and episode.status == "SCHEDULED":
            return {"status": "ALREADY_SCHEDULED", "youtube_video_id": episode.youtube_video_id}
        if resume_existing and episode.status not in {"UPLOAD_POSTPROCESSING", "UPLOAD_POSTPROCESSING_FAILED", "PUBLISH_RESULT_UNKNOWN"}:
            raise RuntimeError(f"Episode status is {episode.status}; existing upload cannot be resumed")
        if not resume_existing and episode.status != "APPROVED_FOR_SCHEDULING":
            raise RuntimeError(f"Episode status is {episode.status}; it is not approved for publishing")
        approval = await session.scalar(
            select(Approval).where(Approval.episode_id == episode_id).order_by(Approval.approved_at.desc())
        )
        if approval is None or not approval.confirm_public_schedule:
            raise RuntimeError("Explicit human approval for public scheduling is missing")
        if not episode.video_path or not Path(episode.video_path).is_file():
            raise FileNotFoundError("Rendered video file is missing")
        script = episode.script or {}
        series = await session.get(Series, episode.series_id)
        language = series.language if series is not None else "English"
        title = script.get("title") or episode.title
        description = script.get("description") or f"{title}\nEducational video created with the Creator Factory."
        tags = script.get("tags") or ["programming", "LangChain", "AI", "Python"]
        paths = {
            "video_path": episode.video_path,
            "thumbnail_path": episode.thumbnail_path,
            "subtitle_path": episode.subtitle_path,
        }
        if resume_existing:
            if episode.scheduled_publish_at is None:
                raise RuntimeError("Existing YouTube upload has no reserved publish time")
            video_id = episode.youtube_video_id
            publish_at = episode.scheduled_publish_at
            episode.status = "UPLOAD_POSTPROCESSING"
        else:
            # Serialize slot allocation across API/worker processes.
            await session.execute(text("SELECT pg_advisory_xact_lock(hashtext('creator_factory_publish_slots'))"))
            occupied_slots = list((await session.scalars(select(Episode.scheduled_publish_at).where(Episode.scheduled_publish_at.is_not(None)))).all())
            publish_at = episode.scheduled_publish_at or next_publish_time(occupied_slots=occupied_slots)
            episode.scheduled_publish_at = publish_at
            episode.status = "UPLOAD_IN_PROGRESS"
        await session.commit()
    if resume_existing:
        await _finish_publish_postprocessing(episode_id, video_id, paths, language, publish_at)
        return {"status": "SCHEDULED", "youtube_video_id": video_id, "publish_at": publish_at.isoformat(), "resumed": True}
    try:
        video_id = await asyncio.to_thread(
            _upload_sync,
            paths["video_path"],
            title,
            description,
            tags,
            episode_id,
            language,
        )
    except Exception:
        from app.db import SessionLocal
        from app.models import Episode

        async with SessionLocal() as session:
            episode = await session.get(Episode, episode_id)
            if episode is not None:
                episode.status = "PUBLISH_RESULT_UNKNOWN"
                await session.commit()
        raise
    # Persist the non-idempotent upload result before making optional follow-up API calls.
    async with SessionLocal() as session:
        episode = await session.get(Episode, episode_id)
        if episode is None:
            raise ValueError("Episode disappeared after YouTube upload")
        episode.youtube_video_id = video_id
        episode.scheduled_publish_at = publish_at
        episode.status = "UPLOAD_POSTPROCESSING"
        await session.commit()
    await _finish_publish_postprocessing(episode_id, video_id, paths, language, publish_at)
    return {"status": "SCHEDULED", "youtube_video_id": video_id, "publish_at": publish_at.isoformat()}


async def _finish_publish_postprocessing(
    episode_id: str,
    video_id: str,
    paths: dict[str, str | None],
    language: str,
    publish_at: datetime,
) -> None:
    from app.db import SessionLocal
    from app.models import Episode

    try:
        await asyncio.to_thread(_set_assets_sync, video_id, paths["thumbnail_path"], paths["subtitle_path"], language)
        await asyncio.to_thread(_schedule_sync, video_id, publish_at)
    except Exception:
        async with SessionLocal() as session:
            episode = await session.get(Episode, episode_id)
            if episode is not None:
                episode.status = "UPLOAD_POSTPROCESSING_FAILED"
                await session.commit()
        raise
    async with SessionLocal() as session:
        episode = await session.get(Episode, episode_id)
        if episode is not None:
            episode.status = "SCHEDULED"
            await session.commit()
