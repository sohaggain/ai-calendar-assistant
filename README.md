# AI Calendar Assistant

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-teal)
![Google Calendar API](https://img.shields.io/badge/Google%20Calendar-API-red)
![Anthropic Claude](https://img.shields.io/badge/LLM-Claude%20%7C%20OpenAI-purple)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED)
![Tests](https://img.shields.io/badge/tests-28%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

A conversational AI agent that books real Google Calendar meetings from
plain-English requests — with OAuth2, LLM function calling, deterministic
availability checking, human-in-the-loop confirmation, and automated email
notification.

> "Book a 30-minute meeting with John tomorrow." → checked against real
> calendar availability → proposed → confirmed → booked → emailed.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Business Problem](#business-problem)
- [Solution](#solution)
- [Key Features](#key-features)
- [Use Cases](#use-cases)
- [System Architecture](#system-architecture)
- [Workflow](#workflow)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [AI Architecture](#ai-architecture)
- [Screenshots](#screenshots)
- [Demo Video](#demo-video)
- [Live Demo](#live-demo)
- [Testing](#testing)
- [Security](#security)
- [Error Handling](#error-handling)
- [Cost Considerations](#cost-considerations)
- [Limitations](#limitations)
- [Future Improvements](#future-improvements)
- [Troubleshooting](#troubleshooting)
- [Author](#author)
- [License](#license)

---

## Project Overview

**AI Calendar Assistant** is a small, production-shaped automation service
that lets a user schedule meetings by typing a normal sentence instead of
opening a calendar app and clicking through availability manually. It
combines LLM-based natural language understanding with deterministic
scheduling logic and real Google Calendar integration.

It's built for anyone who fields "let's grab 30 minutes" requests
repeatedly — founders, sales reps, recruiters, support/CS teams — and wants
that to be a one-line conversational action instead of a context switch.

## Business Problem

Manually scheduling meetings involves checking a calendar, finding a free
slot, drafting an invite, and often a back-and-forth email/Slack thread to
confirm — small friction repeated dozens of times a week for anyone
customer- or candidate-facing.

## Solution

The assistant exposes a single conversational endpoint. It understands the
request, checks real calendar availability (not a guess), proposes a slot,
waits for a human "yes", then creates the event and emails a confirmation —
automating the mechanical steps while keeping a human in control of the
final decision.

## Key Features

- **Natural language booking** — "Book 30 minutes with John tomorrow afternoon"
- **Real Google Calendar availability** — checks Free/Busy, not a static assumption
- **Working-hours aware** — only proposes slots inside configured business hours
- **Human-in-the-loop confirmation** — nothing is booked without an explicit "yes"
- **Idempotent booking** — safe against duplicate confirm requests/retries
- **Automated email confirmation** — sent on top of the native Calendar invite
- **Swappable LLM provider** — Anthropic Claude or OpenAI, same interface
- **API-key protected REST API** — ready to sit behind a chat UI, Slack bot, or IVR

## Use Cases

- A founder's AI assistant handling "grab time with X" requests from email/Slack
- A recruiting team's scheduling bot for candidate screening calls
- A sales team's "book a demo" automation embedded in a website chat widget
- Internal ops tooling for scheduling recurring 1:1s

## System Architecture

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
    ORCH --> SESSION[(Session Store)]
    ORCH -->|on confirm| CAL
    CAL --> EMAIL[Email Service]
    EMAIL --> SMTP[(SMTP Provider)]
```

Full architecture detail, sequence diagram, and design rationale:
[`docs/architecture.md`](docs/architecture.md).

## Workflow

```
User message
    ↓
LLM extracts intent (attendee, duration, date/time phrases)
    ↓
Resolve attendee email + resolve date/time (deterministic)
    ↓
Check Google Calendar Free/Busy → find next open slot
    ↓
Propose slot → await user confirmation
    ↓
On "yes": create Calendar event (idempotent) + send confirmation email
```

## Tech Stack

| Category | Technology |
|---|---|
| Language | Python 3.12 |
| Backend | FastAPI, Pydantic / pydantic-settings |
| AI | Anthropic Claude (default) or OpenAI — LLM tool/function calling |
| Calendar | Google Calendar API v3, OAuth2 (google-auth, google-api-python-client) |
| Email | SMTP (`smtplib`) |
| Resilience | `tenacity` (retry with exponential backoff) |
| Testing | `pytest`, `pytest-mock`, `pytest-cov`, FastAPI `TestClient` |
| DevOps | Docker, docker-compose, GitHub Actions CI |
| Cloud (reference) | AWS ECS Fargate, ElastiCache Redis, Secrets Manager, SES, CloudWatch |

## Project Structure

```text
ai-calendar-assistant/
├── src/
│   ├── main.py                    # FastAPI app + auth
│   ├── config.py                  # Environment-based settings
│   ├── agent/
│   │   ├── nlu_agent.py           # LLM tool-calling intent extraction
│   │   └── orchestrator.py        # Core booking workflow / state machine
│   ├── services/
│   │   ├── calendar_service.py    # Google Calendar free/busy + event creation
│   │   ├── contacts_service.py    # Name → email resolution
│   │   ├── email_service.py       # SMTP confirmation email
│   │   └── session_store.py       # Pending-confirmation state
│   ├── auth/google_oauth.py       # OAuth2 token storage/refresh
│   ├── models/schemas.py          # Pydantic request/response/domain models
│   └── utils/                     # Logger, deterministic date/time parser
├── tests/{unit,integration,e2e}/  # 28 tests, all mocked, no live API calls
├── prompts/                       # System prompt + labeled extraction examples
├── docs/                          # Architecture, setup, API, security, deployment...
├── docker/                        # Dockerfile + docker-compose.yml
├── scripts/setup_google_oauth.py  # One-time interactive OAuth setup
├── config/contacts.example.json   # Contact book template
└── .github/workflows/ci.yml       # Lint + test + Docker build on every push
```

## Installation

```bash
git clone https://github.com/sohaggain/ai-calendar-assistant.git
cd ai-calendar-assistant
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # fill in your credentials
python scripts/setup_google_oauth.py
cp config/contacts.example.json config/contacts.json
uvicorn src.main:app --reload
```

Full walkthrough: [`docs/setup.md`](docs/setup.md).

## Environment Variables

See [`.env.example`](.env.example) for the complete list. Key variables:

| Variable | Purpose |
|---|---|
| `LLM_PROVIDER` | `anthropic` or `openai` |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | LLM provider credential |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google OAuth app credentials |
| `GOOGLE_CALENDAR_ID` | Calendar to manage (default `primary`) |
| `ORGANIZER_TIMEZONE` | Timezone for working hours + slot proposals |
| `API_KEY` | Static key required to call `/chat` |
| `SMTP_*` | Confirmation email sending (optional) |

Never commit real values — `.env` is gitignored.

## API Documentation

Full reference: [`docs/api.md`](docs/api.md). Interactive Swagger UI at
`/docs` once running.

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "x-api-key: <API_KEY>" \
  -d '{"message": "Book a 30-minute meeting with John tomorrow."}'
```

## AI Architecture

- **Model**: Claude (`claude-sonnet-4-6`) by default, OpenAI as a drop-in alternative.
- **Prompt strategy**: a narrow system prompt (`prompts/system_prompt.txt`)
  restricts the model to one job — extraction — via a single mandatory tool call.
- **Structured output**: enforced via a strict JSON tool schema
  (`EXTRACTION_TOOL_SCHEMA`), parsed into a typed `MeetingIntent` Pydantic model.
- **Guardrails**: the model never resolves dates or decides availability —
  that's deterministic code — and never receives calendar-write or
  email-send tools, bounding its possible actions to language extraction only.
- **Memory**: none required — each request is stateless at the LLM layer;
  conversation state (pending confirmation) is tracked outside the model in
  `SessionStore`.

Full rationale: [`docs/architecture.md`](docs/architecture.md).

## Screenshots

Screenshots will be added after live deployment. Planned captures:

```text
docs/screenshots/01-swagger-docs.png
docs/screenshots/02-chat-request.png
docs/screenshots/03-chat-confirmation.png
docs/screenshots/04-calendar-event-created.png
docs/screenshots/05-confirmation-email.png
docs/screenshots/06-test-suite-passing.png
```

## Demo Video

Demo video will be added after implementation review.

## Live Demo

Live demo: Not publicly deployed yet.

## Testing

```bash
pytest tests/ -v --cov=src --cov-report=term-missing
```

28 tests across unit, integration, and end-to-end layers — all external
calls (LLM, Google Calendar, SMTP) are mocked. Details:
[`docs/testing.md`](docs/testing.md).

## Security

API key auth, OAuth2 (not a broad service account) for Google access, strict
LLM output schema, attendee email sourced only from a trusted contact store
(never from raw LLM output), and mandatory human confirmation before any
write. Full checklist: [`docs/security.md`](docs/security.md).

## Error Handling

- Google Calendar API calls retry transient `429/500/502/503/504` errors
  with exponential backoff (`tenacity`), then surface a friendly failure
  message rather than a stack trace.
- SMTP failures are caught and logged without failing the overall booking
  (the Calendar invite already reached the attendee).
- Invalid/ambiguous date phrases raise a `DateResolutionError`, converted to
  a clear conversational response asking the user to rephrase.
- Duplicate confirmations are handled idempotently at the Calendar API layer
  via an `idempotency_key` extended property.
- All unhandled exceptions are caught at the API boundary, logged with full
  detail server-side, and returned to the client as a generic `500` — no
  internals are leaked.

## Cost Considerations

- **LLM cost**: one short tool-calling request per user message (~200–400
  input tokens, small structured output) — negligible per booking; monitor
  via provider dashboards as volume grows.
- **Google Calendar API**: free within generous default quotas for this use case.
- **SMTP**: cost depends on provider (many offer free tiers at this volume).
- **Infrastructure**: near-zero at low volume on a single small container;
  see `docs/deployment.md` for the AWS reference architecture once scaling.

No specific dollar figures are claimed here since real usage volume hasn't
been measured yet — see `docs/deployment.md` when moving to production.

## Limitations

- Single organizer calendar, not a multi-user scheduling platform.
- Attendee resolution depends on a local contact file, not a live CRM/directory.
- In-memory session store — pending confirmations are lost on process
  restart or when running multiple workers (documented, Redis is the fix).
- No rate limiting yet (documented as a pre-production requirement).
- English natural-language input only, not yet evaluated on other languages.
- No automated evaluation harness for LLM extraction accuracy yet (manual
  eval process documented in `docs/testing.md`).

## Future Improvements

- Redis-backed session store for multi-worker deployment
- Rescheduling/cancellation of existing bookings via the same conversational interface
- Slack / WhatsApp front-end using the same `/chat` API
- Multi-calendar / multi-organizer support
- Automated LLM extraction accuracy eval harness (using `prompts/extraction_prompt.txt` as fixtures)
- CRM-backed contact resolution (HubSpot/Salesforce) instead of a local JSON file

## Troubleshooting

Common issues and fixes: [`docs/troubleshooting.md`](docs/troubleshooting.md).

## Author

**Sohag Gain**
AI Automation Engineer | AI Agent Engineer | AI Solutions Builder | Entrepreneur

- Website: [sohaggain.com](https://sohaggain.com)
- GitHub: [github.com/sohaggain](https://github.com/sohaggain)
- LinkedIn: [linkedin.com/in/sohaggain](https://www.linkedin.com/in/sohaggain/)
- Company: AI Smart Galaxy

## License

MIT — see [`LICENSE`](LICENSE). Permissive, free for commercial and personal use with attribution.
