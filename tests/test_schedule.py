from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.services.youtube import _youtube_language_code, next_publish_time


def test_next_publish_time_is_future_and_on_configured_weekday():
    now = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
    result = next_publish_time(now)
    local = result.astimezone(ZoneInfo("Asia/Kolkata"))
    assert result > now
    assert local.strftime("%a")[:3] in {"Tue", "Fri"}
    assert (local.hour, local.minute) == (18, 0)


def test_scheduler_skips_already_occupied_publish_slot():
    now = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
    occupied = [datetime(2026, 11, 24, 12, 30, tzinfo=UTC)]  # Tue 18:00 IST
    result = next_publish_time(now, occupied_slots=occupied)
    local = result.astimezone(ZoneInfo("Asia/Kolkata"))
    assert local.strftime("%a")[:3] == "Fri"
    assert (local.hour, local.minute) == (18, 0)


def test_youtube_language_metadata_uses_configured_language():
    assert _youtube_language_code("Telugu") == "te"
    assert _youtube_language_code("en") == "en"
    assert _youtube_language_code("Unknown language name") is None
