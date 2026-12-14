from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.services.youtube import next_publish_time


def test_next_publish_time_is_future_and_on_configured_weekday():
    now = datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)
    result = next_publish_time(now)
    local = result.astimezone(ZoneInfo("Asia/Kolkata"))
    assert result > now
    assert local.strftime("%a")[:3] in {"Tue", "Fri"}
    assert (local.hour, local.minute) == (18, 0)


def test_scheduler_skips_already_occupied_publish_slot():
    now = datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)
    occupied = [datetime(2026, 11, 24, 12, 30, tzinfo=timezone.utc)]  # Tue 18:00 IST
    result = next_publish_time(now, occupied_slots=occupied)
    local = result.astimezone(ZoneInfo("Asia/Kolkata"))
    assert local.strftime("%a")[:3] == "Fri"
    assert (local.hour, local.minute) == (18, 0)
