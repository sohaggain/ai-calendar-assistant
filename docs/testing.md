# Testing

## Test suite overview

| Layer | Location | What it covers |
|---|---|---|
| Unit | `tests/unit/test_date_parser.py` | Deterministic date/time phrase resolution |
| Unit | `tests/unit/test_contacts_service.py` | Name → email lookup, persistence |
| Unit | `tests/unit/test_calendar_service.py` | Slot-finding logic against mocked Google Free/Busy responses |
| Unit | `tests/unit/test_nlu_agent.py` | LLM tool-calling wrapper, with the Anthropic client mocked |
| Integration | `tests/integration/test_orchestrator.py` | Full booking workflow (propose → confirm/cancel → email) with all external services mocked |
| E2E | `tests/e2e/test_api.py` | FastAPI endpoints via `TestClient`, including auth enforcement |

**28 tests, all passing**, covering the happy path, missing-information
branches, unknown-contact handling, cancellation, and expired-session
handling.

## Running tests

```bash
pytest tests/ -v
```

With coverage:

```bash
pytest tests/ -v --cov=src --cov-report=term-missing
```

Run a single layer:

```bash
pytest tests/unit -v
pytest tests/integration -v
pytest tests/e2e -v
```

## What is intentionally mocked

No test suite call ever hits a real external API — Google Calendar, the
Anthropic/OpenAI API, and SMTP are mocked in every test, so `pytest` runs
offline, deterministically, and without cost. Live-integration verification
(actually booking a real calendar event) is a manual step during setup —
see `docs/setup.md` step 7.

## AI-specific testing notes

Since the LLM call is mocked with fixed tool-call outputs
(`tests/unit/test_nlu_agent.py`), these tests validate the *wrapper code*
(schema handling, provider dispatch, error handling) rather than the live
model's extraction accuracy. To evaluate real extraction quality:

1. Use `prompts/extraction_prompt.txt` as a labeled example set.
2. Run each example message through `NluAgent.extract_intent()` against the
   real API and diff the result against the expected JSON.
3. Track accuracy on: attendee detection, duration parsing, date/time
   phrase extraction, and correct `missing_fields` flagging.

This is a lightweight manual eval loop; a `pytest`-driven eval harness
(comparing against the fixtures in `prompts/extraction_prompt.txt`) is
listed under Future Improvements in the README.

## CI

`.github/workflows/ci.yml` runs `ruff` lint + the full `pytest` suite +
a Docker build on every push and pull request to `main`.
