from datetime import datetime, timedelta
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

import pytest

from src.agent.orchestrator import BookingOrchestrator
from src.models.schemas import BookingStage, CalendarEvent, MeetingIntent, TimeSlot
from src.services.session_store import session_store

TZ = ZoneInfo("Asia/Dhaka")


@pytest.fixture(autouse=True)
def clear_sessions():
    session_store._store.clear()
    yield
    session_store._store.clear()


def _orchestrator_with_mocks(intent: MeetingIntent, slot: TimeSlot, attendee_email="john@example.com"):
    nlu_agent = MagicMock()
    nlu_agent.extract_intent.return_value = intent

    calendar_service = MagicMock()
    calendar_service.find_next_available_slot.return_value = slot
    calendar_service.create_event.return_value = CalendarEvent(
        id="evt_123",
        summary="Meeting with John",
        start=slot.start,
        end=slot.end,
        attendee_email=attendee_email,
        html_link="https://calendar.google.com/event?eid=evt_123",
    )

    contacts_service = MagicMock()
    contacts_service.resolve_email.return_value = attendee_email

    email_service = MagicMock()
    email_service.send_booking_confirmation.return_value = True

    orchestrator = BookingOrchestrator(
        nlu_agent=nlu_agent,
        calendar_service=calendar_service,
        contacts_service=contacts_service,
        email_service=email_service,
    )
    return orchestrator, calendar_service, email_service


def test_full_booking_flow_confirm():
    tomorrow = datetime.now(TZ) + timedelta(days=1)
    slot = TimeSlot(start=tomorrow.replace(hour=9, minute=0), end=tomorrow.replace(hour=9, minute=30))

    intent = MeetingIntent(
        is_booking_request=True,
        attendee_name="John",
        duration_minutes=30,
        date_phrase="tomorrow",
        time_phrase=None,
        title="Meeting with John",
        missing_fields=[],
    )

    orchestrator, calendar_service, email_service = _orchestrator_with_mocks(intent, slot)

    # Step 1: initial request -> proposes a slot
    response1 = orchestrator.handle_message("Book a 30-minute meeting with John tomorrow.", session_id=None)
    assert response1.stage == BookingStage.AWAITING_CONFIRMATION
    assert response1.session_id

    # Step 2: user confirms -> event created + email sent
    response2 = orchestrator.handle_message("yes", session_id=response1.session_id)
    assert response2.stage == BookingStage.CONFIRMED
    assert response2.event_link == "https://calendar.google.com/event?eid=evt_123"
    calendar_service.create_event.assert_called_once()
    email_service.send_booking_confirmation.assert_called_once()


def test_full_booking_flow_cancel():
    tomorrow = datetime.now(TZ) + timedelta(days=1)
    slot = TimeSlot(start=tomorrow.replace(hour=9, minute=0), end=tomorrow.replace(hour=9, minute=30))

    intent = MeetingIntent(
        is_booking_request=True,
        attendee_name="John",
        duration_minutes=30,
        date_phrase="tomorrow",
        missing_fields=[],
    )

    orchestrator, calendar_service, email_service = _orchestrator_with_mocks(intent, slot)

    response1 = orchestrator.handle_message("Book a meeting with John tomorrow.", session_id=None)
    response2 = orchestrator.handle_message("no", session_id=response1.session_id)

    assert response2.stage == BookingStage.FAILED
    calendar_service.create_event.assert_not_called()
    email_service.send_booking_confirmation.assert_not_called()


def test_missing_attendee_asks_for_info():
    intent = MeetingIntent(is_booking_request=True, missing_fields=["attendee_name"])
    orchestrator, calendar_service, _ = _orchestrator_with_mocks(intent, TimeSlot(
        start=datetime.now(TZ), end=datetime.now(TZ) + timedelta(minutes=30)
    ))

    response = orchestrator.handle_message("Book a meeting tomorrow.", session_id=None)
    assert response.stage == BookingStage.NEEDS_INFO
    calendar_service.find_next_available_slot.assert_not_called()


def test_unknown_contact_asks_for_email():
    intent = MeetingIntent(
        is_booking_request=True, attendee_name="Unknown Person", date_phrase="tomorrow", missing_fields=[]
    )
    orchestrator, _calendar_service, _ = _orchestrator_with_mocks(
        intent, TimeSlot(start=datetime.now(TZ), end=datetime.now(TZ) + timedelta(minutes=30))
    )
    orchestrator._contacts_service.resolve_email.return_value = None

    response = orchestrator.handle_message("Book a meeting with Unknown Person tomorrow.", session_id=None)
    assert response.stage == BookingStage.NEEDS_INFO
    assert "email address" in response.message.lower()


def test_repeated_confirm_is_idempotent_at_calendar_layer():
    """
    The orchestrator deletes the session after confirmation, so a second
    'yes' with the same session_id correctly reports the session expired.
    Idempotency for near-simultaneous duplicate confirms is enforced at the
    Calendar API layer via the idempotency_key (see calendar_service tests).
    """
    tomorrow = datetime.now(TZ) + timedelta(days=1)
    slot = TimeSlot(start=tomorrow.replace(hour=9, minute=0), end=tomorrow.replace(hour=9, minute=30))
    intent = MeetingIntent(
        is_booking_request=True, attendee_name="John", date_phrase="tomorrow", missing_fields=[]
    )
    orchestrator, _calendar_service, _ = _orchestrator_with_mocks(intent, slot)

    response1 = orchestrator.handle_message("Book a meeting with John tomorrow.", session_id=None)
    orchestrator.handle_message("yes", session_id=response1.session_id)
    response3 = orchestrator.handle_message("yes", session_id=response1.session_id)

    assert response3.stage == BookingStage.FAILED
    assert "expired" in response3.message.lower()
