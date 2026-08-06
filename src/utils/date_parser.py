"""
Resolves natural-language date/time phrases ("tomorrow", "next Monday",
"2pm", "morning") into concrete datetimes in the organizer's timezone.

This is intentionally a deterministic, testable rule-based parser rather
than relying on the LLM for date arithmetic — LLMs are unreliable at exact
date math, so we only use the LLM to *extract the phrase* and resolve the
phrase to a real date/time here in code.
"""

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from dateutil import parser as dateutil_parser

WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}

DAYPART_DEFAULT_HOUR = {
    "morning": 9,
    "afternoon": 14,
    "evening": 17,
}


class DateResolutionError(ValueError):
    """Raised when a date/time phrase cannot be confidently resolved."""


def resolve_date_phrase(phrase: str | None, now: datetime, tz: ZoneInfo) -> datetime:
    """Resolve a date phrase to a date (midnight) in the given timezone."""
    if not phrase:
        raise DateResolutionError("No date phrase provided")

    phrase = phrase.strip().lower()
    today = now.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)

    if phrase in ("today",):
        return today
    if phrase in ("tomorrow",):
        return today + timedelta(days=1)
    if phrase in ("day after tomorrow",):
        return today + timedelta(days=2)

    match = re.match(r"next\s+(\w+)", phrase)
    if match and match.group(1) in WEEKDAYS:
        target = WEEKDAYS[match.group(1)]
        delta = (target - today.weekday() + 7) % 7
        delta = delta + 7 if delta == 0 else delta
        return today + timedelta(days=delta)

    if phrase in WEEKDAYS:
        target = WEEKDAYS[phrase]
        delta = (target - today.weekday() + 7) % 7
        delta = delta if delta != 0 else 7  # "monday" means the upcoming one
        return today + timedelta(days=delta)

    # Fall back to a general parser (handles "August 10", "2026-08-10", etc.)
    try:
        parsed = dateutil_parser.parse(phrase, default=today, fuzzy=True)
        return parsed.replace(tzinfo=tz) if parsed.tzinfo is None else parsed
    except (ValueError, OverflowError) as exc:
        raise DateResolutionError(f"Could not resolve date phrase: '{phrase}'") from exc


def resolve_time_phrase(phrase: str | None, date: datetime, tz: ZoneInfo) -> datetime | None:
    """Resolve a time phrase onto a specific date. Returns None if unspecified."""
    if not phrase:
        return None

    phrase = phrase.strip().lower()

    if phrase in DAYPART_DEFAULT_HOUR:
        hour = DAYPART_DEFAULT_HOUR[phrase]
        return date.replace(hour=hour, minute=0, second=0, microsecond=0, tzinfo=tz)

    try:
        parsed = dateutil_parser.parse(phrase, default=date, fuzzy=True)
        return parsed.replace(tzinfo=tz) if parsed.tzinfo is None else parsed
    except (ValueError, OverflowError) as exc:
        raise DateResolutionError(f"Could not resolve time phrase: '{phrase}'") from exc
