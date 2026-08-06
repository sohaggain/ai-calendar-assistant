# Architecture

## Overview

AI Calendar Assistant converts a natural-language request such as
*"Book a 30-minute meeting with John tomorrow"* into a confirmed Google
Calendar event with an automated confirmation email — with a human
confirmation step in between so no meeting is ever booked without explicit
user consent.

## High-level architecture

```mermaid
flowchart TD
    U[User message] --> API[FastAPI /chat endpoint]
    API --> ORCH[Booking Orchestrator]
    ORCH --> NLU[NLU Agent - LLM tool calling]
    NLU -->|MeetingIntent| ORCH
    ORCH --> CONTACTS[Contacts Service]
    ORCH --> DATE[Date Resolver - deterministic]
    ORCH --> CAL[Calendar Service]
    CAL --> GCAL[(Google Calendar API)]
    ORCH --> SESSION[(Session Store - pending confirmation)]
    ORCH -->|on confirm| CAL
    CAL --> EMAIL[Email Service]
    EMAIL --> SMTP[(SMTP Provider)]
```

## Step-by-step workflow

```mermaid
sequenceDiagram
    participant User
    participant API as FastAPI
    participant Orch as Orchestrator
    participant LLM as NLU Agent (LLM)
    participant Cal as Calendar Service
    participant Email as Email Service

    User->>API: "Book a 30-minute meeting with John tomorrow"
    API->>Orch: handle_message()
    Orch->>LLM: extract_meeting_intent (tool call)
    LLM-->>Orch: {attendee: John, duration: 30, date_phrase: "tomorrow"}
    Orch->>Orch: resolve contact + resolve date (deterministic)
    Orch->>Cal: find_next_available_slot()
    Cal-->>Orch: proposed TimeSlot
    Orch->>Orch: store PendingBooking (session_id)
    Orch-->>User: "Found 9:00 AM tomorrow with John. Confirm? (yes/no)"
    User->>API: "yes" + session_id
    API->>Orch: handle_message()
    Orch->>Cal: create_event() [idempotent]
    Cal-->>Orch: CalendarEvent (invite sent to attendee automatically)
    Orch->>Email: send_booking_confirmation()
    Email-->>Orch: sent
    Orch-->>User: "Booked! Calendar invite + email sent."
```

## Why this design

**LLM is used only for language understanding, not decision-making.**
The model extracts *raw phrases* ("tomorrow", "2pm") via a strict tool
schema; a separate deterministic module (`src/utils/date_parser.py`)
resolves those phrases into real datetimes, and calendar availability is
computed entirely in code against the Google Calendar Free/Busy API. This
bounds the "AI agency" in the system: the LLM can never accidentally invent
a date, double-book a slot, or bypass the confirmation step.

**Human-in-the-loop confirmation.** No calendar event is created until the
user explicitly replies "yes" to a proposed slot. This mirrors how a human
assistant would behave and avoids irreversible actions from a single
ambiguous message.

**Idempotent event creation.** The confirmation session_id is stored as a
private extended property on the created event. If a confirm request is
retried (e.g. due to a network blip and client retry), the same event is
returned instead of a duplicate being created.

## Components

| Component | Responsibility |
|---|---|
| `src/main.py` | FastAPI transport layer, API key auth, request/response mapping |
| `src/agent/orchestrator.py` | Core booking workflow / state machine |
| `src/agent/nlu_agent.py` | LLM tool-calling wrapper for intent extraction |
| `src/utils/date_parser.py` | Deterministic date/time phrase resolution |
| `src/services/calendar_service.py` | Google Calendar free/busy + event creation |
| `src/services/contacts_service.py` | Name → email resolution |
| `src/services/email_service.py` | SMTP confirmation email |
| `src/services/session_store.py` | In-memory pending-booking state |
| `src/auth/google_oauth.py` | OAuth2 token storage/refresh |

## Assumptions

These assumptions were made because they were not specified in the original
brief, and are called out explicitly per engineering practice:

1. **Attendee directory**: no live CRM was specified, so attendee names are
   resolved via a local JSON contact book (`config/contacts.json`). Swappable
   for HubSpot/Workspace Directory/CRM lookup behind the same interface.
2. **Single calendar**: the assistant manages one organizer calendar
   (`GOOGLE_CALENDAR_ID`, default `primary`), not a multi-calendar / multi-user
   scheduling system.
3. **Working hours**: default 9:00–18:00 in the organizer's timezone
   (`ORGANIZER_TIMEZONE`), configurable via environment variables.
4. **Session storage**: in-memory, single-process. Documented in
   `docs/deployment.md` as the first thing to swap for Redis when scaling
   beyond one worker.
5. **Ambiguous slot conflicts**: when the requested time is busy, the
   assistant proposes the *next available* slot rather than failing outright.

## Maturity level

**MVP / Development** — core workflow is implemented and tested with mocks;
it has not yet been run against a live Google Calendar/production traffic.
See `docs/deployment.md` for what's required to move to Production.
