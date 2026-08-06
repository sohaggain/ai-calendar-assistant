from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from src.utils.date_parser import (
    DateResolutionError,
    resolve_date_phrase,
    resolve_time_phrase,
)

TZ = ZoneInfo("Asia/Dhaka")
NOW = datetime(2026, 8, 6, 10, 0, tzinfo=TZ)  # Thursday


def test_resolve_today():
    result = resolve_date_phrase("today", NOW, TZ)
    assert result.date().isoformat() == "2026-08-06"


def test_resolve_tomorrow():
    result = resolve_date_phrase("tomorrow", NOW, TZ)
    assert result.date().isoformat() == "2026-08-07"


def test_resolve_day_after_tomorrow():
    result = resolve_date_phrase("day after tomorrow", NOW, TZ)
    assert result.date().isoformat() == "2026-08-08"


def test_resolve_next_weekday():
    # NOW is Thursday 2026-08-06; "next Monday" should be 2026-08-10
    result = resolve_date_phrase("next monday", NOW, TZ)
    assert result.date().isoformat() == "2026-08-10"


def test_resolve_bare_weekday_upcoming():
    # "friday" from a Thursday should resolve to the very next day
    result = resolve_date_phrase("friday", NOW, TZ)
    assert result.date().isoformat() == "2026-08-07"


def test_resolve_none_raises():
    with pytest.raises(DateResolutionError):
        resolve_date_phrase(None, NOW, TZ)


def test_resolve_time_phrase_daypart():
    date = resolve_date_phrase("tomorrow", NOW, TZ)
    result = resolve_time_phrase("morning", date, TZ)
    assert result.hour == 9


def test_resolve_time_phrase_explicit():
    date = resolve_date_phrase("tomorrow", NOW, TZ)
    result = resolve_time_phrase("2pm", date, TZ)
    assert result.hour == 14


def test_resolve_time_phrase_none_returns_none():
    date = resolve_date_phrase("tomorrow", NOW, TZ)
    assert resolve_time_phrase(None, date, TZ) is None
