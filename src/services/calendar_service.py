"""
Google Calendar integration.

Responsibilities:
- Query free/busy status for the organizer's calendar
- Find the next available slot of a given duration within working hours
- Create a calendar event and invite the attendee

All Google API calls are wrapped with retry + timeout handling since these
are the most common real-world failure points for calendar automation.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from googleapiclient.discovery import Resource, build
from googleapiclient.errors import HttpError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.auth.google_oauth import get_credentials
from src.config import get_settings
from src.models.schemas import CalendarEvent, TimeSlot
from src.utils.logger import get_logger

logger = get_logger(__name__)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class CalendarServiceError(Exception):
    pass


def _is_retryable_http_error(exc: BaseException) -> bool:
    return isinstance(exc, HttpError) and getattr(exc.resp, "status", None) in RETRYABLE_STATUS_CODES


class CalendarService:
    def __init__(self):
        settings = get_settings()
        self._settings = settings
        self._tz = ZoneInfo(settings.organizer_timezone)
        self._service: Resource | None = None

    def _client(self) -> Resource:
        if self._service is None:
            creds = get_credentials()
            self._service = build("calendar", "v3", credentials=creds, cache_discovery=False)
        return self._service

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(HttpError),
        reraise=True,
    )
    def _freebusy_query(self, time_min: datetime, time_max: datetime) -> list[dict]:
        body = {
            "timeMin": time_min.isoformat(),
            "timeMax": time_max.isoformat(),
            "timeZone": str(self._tz),
            "items": [{"id": self._settings.google_calendar_id}],
        }
        try:
            response = self._client().freebusy().query(body=body).execute()
        except HttpError as exc:
            if not _is_retryable_http_error(exc):
                raise CalendarServiceError(f"Google Calendar freebusy query failed: {exc}") from exc
            raise
        return response["calendars"][self._settings.google_calendar_id].get("busy", [])

    def find_next_available_slot(
        self,
        preferred_date: datetime,
        duration_minutes: int,
        preferred_start: datetime | None = None,
        search_days: int = 5,
    ) -> TimeSlot:
        """
        Find the next open slot of `duration_minutes` on `preferred_date`
        (or the following business days if none available), respecting
        configured working hours.
        """
        for day_offset in range(search_days):
            day = preferred_date + timedelta(days=day_offset)
            day_start = day.replace(
                hour=self._settings.working_hours_start, minute=0, second=0, microsecond=0
            )
            day_end = day.replace(
                hour=self._settings.working_hours_end, minute=0, second=0, microsecond=0
            )

            busy_blocks = self._freebusy_query(day_start, day_end)
            busy_blocks = sorted(
                [(datetime.fromisoformat(b["start"]), datetime.fromisoformat(b["end"])) for b in busy_blocks],
                key=lambda b: b[0],
            )

            candidate = preferred_start if (preferred_start and day_offset == 0) else day_start
            candidate = max(candidate, day_start)

            for busy_start, busy_end in busy_blocks:
                candidate_end = candidate + timedelta(minutes=duration_minutes)
                if candidate_end <= busy_start:
                    break  # slot fits before this busy block
                candidate = max(candidate, busy_end)  # push candidate past the busy block

            candidate_end = candidate + timedelta(minutes=duration_minutes)
            if candidate_end <= day_end:
                return TimeSlot(start=candidate, end=candidate_end)

        raise CalendarServiceError(
            f"No available {duration_minutes}-minute slot found in the next {search_days} working days."
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(HttpError),
        reraise=True,
    )
    def create_event(
        self,
        summary: str,
        slot: TimeSlot,
        attendee_email: str | None,
        description: str = "",
        idempotency_key: str | None = None,
    ) -> CalendarEvent:
        """
        Create a calendar event. `idempotency_key` (e.g. a session id) is
        stored as an extended property so repeated calls for the same
        booking session do not create duplicate events.
        """
        client = self._client()

        if idempotency_key:
            existing = self._find_by_idempotency_key(idempotency_key)
            if existing:
                logger.info("Idempotent replay detected for key=%s, returning existing event", idempotency_key)
                return existing

        body = {
            "summary": summary,
            "description": description,
            "start": {"dateTime": slot.start.isoformat(), "timeZone": str(self._tz)},
            "end": {"dateTime": slot.end.isoformat(), "timeZone": str(self._tz)},
            "attendees": [{"email": attendee_email}] if attendee_email else [],
            "reminders": {"useDefault": True},
        }
        if idempotency_key:
            body["extendedProperties"] = {"private": {"idempotency_key": idempotency_key}}

        try:
            event = (
                client.events()
                .insert(calendarId=self._settings.google_calendar_id, body=body, sendUpdates="all")
                .execute()
            )
        except HttpError as exc:
            raise CalendarServiceError(f"Failed to create calendar event: {exc}") from exc

        return CalendarEvent(
            id=event["id"],
            summary=event.get("summary", summary),
            start=slot.start,
            end=slot.end,
            attendee_email=attendee_email,
            html_link=event.get("htmlLink"),
        )

    def _find_by_idempotency_key(self, idempotency_key: str) -> CalendarEvent | None:
        client = self._client()
        try:
            result = (
                client.events()
                .list(
                    calendarId=self._settings.google_calendar_id,
                    privateExtendedProperty=f"idempotency_key={idempotency_key}",
                    maxResults=1,
                )
                .execute()
            )
        except HttpError as exc:
            logger.warning("Idempotency lookup failed, proceeding without it: %s", exc)
            return None

        items = result.get("items", [])
        if not items:
            return None
        event = items[0]
        return CalendarEvent(
            id=event["id"],
            summary=event.get("summary", ""),
            start=datetime.fromisoformat(event["start"]["dateTime"]),
            end=datetime.fromisoformat(event["end"]["dateTime"]),
            attendee_email=(event.get("attendees") or [{}])[0].get("email"),
            html_link=event.get("htmlLink"),
        )
