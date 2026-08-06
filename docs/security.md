# Security

## Secrets management
- No credentials are hardcoded anywhere in source. All secrets (LLM API
  keys, Google OAuth client secret, SMTP password, service `API_KEY`) are
  loaded from environment variables via `src/config.py` (`pydantic-settings`).
- `.env`, `config/token.json`, and `config/contacts.json` are excluded via
  `.gitignore`. Only `.env.example` / `config/contacts.example.json` are
  committed.
- The stored Google refresh token (`config/token.json`) is written with
  `chmod 600` (owner-read/write only) — see `src/auth/google_oauth.py`.
- Production deployments should move secrets into a managed secrets store
  (see `docs/deployment.md`) rather than files/`.env`.

## Authentication
- `/chat` requires a static `x-api-key` header, validated in
  `src/main.py::verify_api_key`. This is intentionally simple for a
  single-tenant assistant; a multi-tenant deployment should upgrade to
  OAuth2/JWT with per-client scopes.
- Google Calendar/Gmail access uses OAuth2 (Authorization Code flow with a
  stored refresh token), never a service account with domain-wide access,
  to keep the assistant scoped to a single authorized calendar.

## Input validation
- All API input is validated by Pydantic models (`ChatRequest`), with
  length limits (`message` capped at 1000 chars) to reduce prompt-injection
  and abuse surface.
- LLM output is constrained to a strict JSON tool schema
  (`EXTRACTION_TOOL_SCHEMA` in `src/agent/nlu_agent.py`) and parsed into a
  typed `MeetingIntent` model — free-form LLM text can never reach the
  calendar or email layers directly.
- Attendee email is only ever sourced from the trusted local contact book
  (`ContactsService`), not accepted verbatim from LLM output, preventing the
  model from redirecting an invite/confirmation email to an attacker-chosen
  address via a crafted message.

## Prompt injection considerations
- The system prompt instructs the model to only ever call the extraction
  tool and never resolve dates itself — this limits the blast radius of a
  prompt-injection attempt embedded in a user message: at worst it can
  cause a wrong (but still schema-valid) `MeetingIntent`, not an unbounded
  action, because the model has no tools to call the calendar or send email.
- Human-in-the-loop confirmation is a second layer of defense: even a
  successfully manipulated intent still requires an explicit "yes" before
  any write occurs.

## Webhook / callback security
- This project does not currently expose inbound webhooks. If a future
  version adds one (e.g. Google Calendar push notifications), it must
  verify the `X-Goog-Channel-Token` and validate the channel ID before
  processing.

## Data privacy / PII
- The only PII handled is: attendee name, attendee email, and meeting
  time/title. No meeting content, transcripts, or other sensitive data is
  processed or stored.
- The contact book is a local file, not synced elsewhere. In production,
  swap for a proper CRM/Directory integration with its own access controls.

## Rate limiting
- Not implemented in this MVP. Documented in `docs/deployment.md` as a
  required addition (API Gateway usage plan or `slowapi`) before public
  exposure, to bound LLM and Calendar API cost.

## Dependency security
- Dependencies are pinned in `requirements.txt`. Run `pip-audit` or enable
  GitHub Dependabot alerts to catch known CVEs.

## Threat considerations checklist

- [x] No secrets committed to git
- [x] `.env` files gitignored, `.env.example` provided
- [x] OAuth2 (not long-lived service account) for Google access
- [x] Refresh token file permissions restricted (0600)
- [x] Static API key required on the booking endpoint
- [x] Input length-validated
- [x] LLM output constrained to a strict tool schema, never freely executed
- [x] Attendee email sourced only from trusted contact store, not LLM output
- [x] Human confirmation required before any calendar write
- [ ] Rate limiting (documented as a pre-production requirement)
- [ ] Multi-tenant auth / RBAC (out of scope for this single-tenant MVP)
