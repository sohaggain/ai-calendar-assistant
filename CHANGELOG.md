# Changelog

All notable changes to this project are documented here.
Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] - 2026-08-06

### Added
- Initial release: conversational AI Calendar Assistant.
- Natural-language intent extraction via LLM tool/function calling (Anthropic Claude, with OpenAI as an interchangeable provider).
- Deterministic date/time phrase resolution (`tomorrow`, `next Monday`, `2pm`, etc.).
- Google Calendar OAuth2 integration: free/busy lookup, working-hours-aware slot finding, idempotent event creation.
- Human-in-the-loop confirmation step before any calendar write.
- SMTP-based booking confirmation email.
- Local JSON contact book for name-to-email resolution.
- FastAPI HTTP API with static API key auth, health check endpoint.
- Unit, integration, and end-to-end test suites (28 tests).
- Docker and docker-compose deployment configuration.
- GitHub Actions CI workflow (lint + test).
