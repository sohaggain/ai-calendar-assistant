"""
Orchestrates the end-to-end booking workflow:

    User message
        -> NLU extraction (LLM tool call)
        -> Resolve attendee + date/time (deterministic)
        -> Find availability (Google Calendar freebusy)
        -> Propose slot & await confirmation (human-in-the-loop)
        -> On confirmation: create event (idempotent) + send confirmation email

This module intentionally contains the *business logic* so it can be unit
tested independently of the FastAPI transport layer.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from src.agent.nlu_agent import NluAgent
from src.config import get_settings
from src.models.schemas import BookingStage, ChatResponse, MeetingIntent
from src.services.calendar_service import CalendarService, CalendarServiceError
from src.services.contacts_service import ContactsService
from src.services.email_service import EmailService
from src.services.session_store import session_store
from src.utils.date_parser import (
    DateResolutionError,
    resolve_date_phrase,
    resolve_time_phrase,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


class BookingError(Exception):
    pass


class BookingOrchestrator:
    def __init__(
        self,
        nlu_agent: NluAgent | None = None,
        calendar_service: CalendarService | None = None,
        contacts_service: ContactsService | None = None,
        email_service: EmailService | None = None,
    ):
        settings = get_settings()
        self._settings = settings
        self._tz = ZoneInfo(settings.organizer_timezone)
        self._nlu_agent = nlu_agent or NluAgent()
        self._calendar_service = calendar_service or CalendarService()
        self._contacts_service = contacts_service or ContactsService(settings.contacts_file)
        self._email_service = email_service or EmailService()

    def handle_message(self, message: str, session_id: str | None) -> ChatResponse:
        # If a session_id is present, this turn is a confirm/cancel reply
        # (or the session has expired) — either way it is NOT a new request.
        if session_id:
            pending = session_store.get(session_id)
            if pending:
                return self._handle_confirmation_reply(message, session_id)
            return ChatResponse(
                session_id=session_id,
                stage=BookingStage.FAILED,
                message="This booking session has expired. Please start a new request.",
            )

        return self._handle_new_request(message)

    # -- New booking request ---------------------------------------------------

    def _handle_new_request(self, message: str) -> ChatResponse:
        intent = self._nlu_agent.extract_intent(message)

        if not intent.is_booking_request:
            return ChatResponse(
                session_id="",
                stage=BookingStage.FAILED,
                message="I can only help with scheduling meetings. Could you rephrase your request?",
            )

        missing = self._compute_missing_fields(intent)
        if missing:
            return ChatResponse(
                session_id="",
                stage=BookingStage.NEEDS_INFO,
                message=f"I need a bit more information: {', '.join(missing)}.",
            )

        attendee_email = self._contacts_service.resolve_email(intent.attendee_name)
        if not attendee_email:
            return ChatResponse(
                session_id="",
                stage=BookingStage.NEEDS_INFO,
                message=(
                    f"I couldn't find an email address for '{intent.attendee_name}'. "
                    "Please provide their email or add them to the contact book."
                ),
            )

        try:
            preferred_date = resolve_date_phrase(intent.date_phrase, datetime.now(self._tz), self._tz)
            preferred_start = resolve_time_phrase(intent.time_phrase, preferred_date, self._tz)
        except DateResolutionError as exc:
            return ChatResponse(session_id="", stage=BookingStage.FAILED, message=str(exc))

        duration = intent.duration_minutes or self._settings.default_meeting_duration_minutes
        title = intent.title or f"Meeting with {intent.attendee_name}"

        try:
            slot = self._calendar_service.find_next_available_slot(
                preferred_date=preferred_date,
                duration_minutes=duration,
                preferred_start=preferred_start,
            )
        except CalendarServiceError as exc:
            logger.error("Availability lookup failed: %s", exc)
            return ChatResponse(
                session_id="",
                stage=BookingStage.FAILED,
                message="I couldn't check calendar availability right now. Please try again shortly.",
            )

        pending = session_store.create(attendee_email=attendee_email, title=title, slot=slot)

        return ChatResponse(
            session_id=pending.session_id,
            stage=BookingStage.AWAITING_CONFIRMATION,
            message=(
                f"I found an open slot: {slot.start.strftime('%A, %d %B %Y at %I:%M %p')} "
                f"with {intent.attendee_name} ({attendee_email}) for {duration} minutes. "
                "Reply 'yes' to confirm or 'no' to cancel."
            ),
            proposed_slot=slot,
        )

    # -- Confirmation reply ------------------------------------------------------

    def _handle_confirmation_reply(self, message: str, session_id: str) -> ChatResponse:
        pending = session_store.get(session_id)
        if not pending:
            return ChatResponse(
                session_id=session_id,
                stage=BookingStage.FAILED,
                message="This booking session has expired. Please start a new request.",
            )

        normalized = message.strip().lower()
        if normalized in ("yes", "y", "confirm", "confirmed", "ok", "sure"):
            try:
                event = self._calendar_service.create_event(
                    summary=pending.title,
                    slot=pending.slot,
                    attendee_email=pending.attendee_email,
                    description="Booked automatically via AI Calendar Assistant.",
                    idempotency_key=session_id,
                )
            except CalendarServiceError as exc:
                logger.error("Event creation failed: %s", exc)
                return ChatResponse(
                    session_id=session_id,
                    stage=BookingStage.FAILED,
                    message="Something went wrong creating the calendar event. Please try again.",
                )

            self._email_service.send_booking_confirmation(pending.attendee_email, event)
            session_store.delete(session_id)

            return ChatResponse(
                session_id=session_id,
                stage=BookingStage.CONFIRMED,
                message=f"Booked! '{event.summary}' is confirmed. A calendar invite and email were sent.",
                proposed_slot=pending.slot,
                event_link=event.html_link,
            )

        if normalized in ("no", "n", "cancel", "cancelled"):
            session_store.delete(session_id)
            return ChatResponse(
                session_id=session_id,
                stage=BookingStage.FAILED,
                message="No problem, the booking was cancelled.",
            )

        return ChatResponse(
            session_id=session_id,
            stage=BookingStage.AWAITING_CONFIRMATION,
            message="Please reply 'yes' to confirm or 'no' to cancel the proposed booking.",
            proposed_slot=pending.slot,
        )

    @staticmethod
    def _compute_missing_fields(intent: MeetingIntent) -> list:
        missing = list(intent.missing_fields)
        if not intent.attendee_name and "attendee_name" not in missing:
            missing.append("attendee_name")
        if not intent.date_phrase and "date_phrase" not in missing:
            missing.append("date_phrase")
        return missing
