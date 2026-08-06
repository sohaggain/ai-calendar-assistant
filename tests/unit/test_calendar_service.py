from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest

from src.services.calendar_service import CalendarService, CalendarServiceError

TZ = ZoneInfo("Asia/Dhaka")


def _make_service():
    with patch("src.services.calendar_service.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            organizer_timezone="Asia/Dhaka",
            google_calendar_id="primary",
            working_hours_start=9,
            working_hours_end=18,
        )
        service = CalendarService()
    return service


def test_find_slot_no_conflicts_returns_start_of_working_hours():
    service = _make_service()
    day = datetime(2026, 8, 7, 0, 0, tzinfo=TZ)

    with patch.object(service, "_freebusy_query", return_value=[]):
        slot = service.find_next_available_slot(preferred_date=day, duration_minutes=30)

    assert slot.start.hour == 9
    assert slot.end == slot.start + timedelta(minutes=30)


def test_find_slot_skips_busy_block():
    service = _make_service()
    day = datetime(2026, 8, 7, 0, 0, tzinfo=TZ)
    busy_start = day.replace(hour=9, minute=0)
    busy_end = day.replace(hour=9, minute=30)

    busy_blocks = [{"start": busy_start.isoformat(), "end": busy_end.isoformat()}]

    with patch.object(service, "_freebusy_query", return_value=busy_blocks):
        slot = service.find_next_available_slot(preferred_date=day, duration_minutes=30)

    assert slot.start >= busy_end


def test_find_slot_falls_through_to_next_day_when_full():
    service = _make_service()
    day = datetime(2026, 8, 7, 0, 0, tzinfo=TZ)
    full_day_busy = [{
        "start": day.replace(hour=9).isoformat(),
        "end": day.replace(hour=18).isoformat(),
    }]

    call_count = {"n": 0}

    def fake_freebusy(time_min, time_max):
        call_count["n"] += 1
        return full_day_busy if call_count["n"] == 1 else []

    with patch.object(service, "_freebusy_query", side_effect=fake_freebusy):
        slot = service.find_next_available_slot(preferred_date=day, duration_minutes=30, search_days=3)

    assert slot.start.date() == (day + timedelta(days=1)).date()


def test_find_slot_raises_when_no_availability_found():
    service = _make_service()
    day = datetime(2026, 8, 7, 0, 0, tzinfo=TZ)
    full_day_busy = [{
        "start": day.replace(hour=9).isoformat(),
        "end": day.replace(hour=18).isoformat(),
    }]

    with patch.object(service, "_freebusy_query", return_value=full_day_busy), pytest.raises(CalendarServiceError):
        service.find_next_available_slot(preferred_date=day, duration_minutes=30, search_days=1)
