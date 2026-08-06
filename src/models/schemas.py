"""
Pydantic models shared across the API, agent, and services layers.
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000, description="Natural language request from the user")
    session_id: str | None = Field(
        default=None,
        description="Existing session id, required when replying to a confirmation prompt",
    )


class MeetingIntent(BaseModel):
    """Structured intent extracted from natural language by the LLM."""

    attendee_name: str | None = None
    attendee_email: EmailStr | None = None
    duration_minutes: int | None = None
    date_phrase: str | None = None  # raw phrase e.g. "tomorrow", "next Monday"
    time_phrase: str | None = None  # raw phrase e.g. "2pm", "morning"
    title: str | None = None
    is_booking_request: bool = True
    missing_fields: list[str] = Field(default_factory=list)


class TimeSlot(BaseModel):
    start: datetime
    end: datetime


class BookingStage(str, Enum):
    NEEDS_INFO = "needs_info"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    CONFIRMED = "confirmed"
    FAILED = "failed"


class ChatResponse(BaseModel):
    session_id: str
    stage: BookingStage
    message: str
    proposed_slot: TimeSlot | None = None
    event_link: str | None = None


class CalendarEvent(BaseModel):
    id: str
    summary: str
    start: datetime
    end: datetime
    attendee_email: EmailStr | None = None
    html_link: str | None = None
