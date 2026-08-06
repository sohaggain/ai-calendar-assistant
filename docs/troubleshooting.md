# Troubleshooting

## "No stored Google credentials found"
Run `python scripts/setup_google_oauth.py` to complete the one-time OAuth
consent flow and generate `config/token.json`.

## "Stored Google refresh token is invalid or revoked"
The token was revoked (e.g. from Google Account → Security → Third-party
access) or the OAuth client was deleted/changed. Re-run
`python scripts/setup_google_oauth.py`.

## `401 Invalid or missing API key`
Set the `x-api-key` header on your request to match the `API_KEY` value in
your `.env`.

## "I couldn't find an email address for '<name>'"
The name wasn't found in `config/contacts.json`. Add it:
```json
{ "name": { "email": "person@example.com" } }
```

## No confirmation email arrives (but the calendar invite works)
SMTP is optional — if `SMTP_HOST`/`SMTP_USERNAME`/`SMTP_PASSWORD`/
`SMTP_FROM_ADDRESS` aren't all set, `EmailService` logs a warning and skips
sending rather than failing the booking (the Google Calendar invite already
notifies the attendee). Fill in the `SMTP_*` variables in `.env` to enable it.

## "This booking session has expired"
Pending confirmations live in memory for `SESSION_TTL_SECONDS` (default 900s
/ 15 minutes) and are lost on process restart. Start a new booking request.

## `ImportError: email-validator is not installed`
Run `pip install -r requirements.txt` again — `email-validator` is pinned
there and required by Pydantic's `EmailStr` type.

## Google API returns 403 / insufficient permissions
Confirm the Calendar API is enabled for your Google Cloud project and that
the OAuth consent screen includes the `calendar` and `gmail.send` scopes
(see `src/auth/google_oauth.py::SCOPES`).

## Rate limited / `429` from Google Calendar
`CalendarService` already retries transient `429/500/502/503/504` errors
with exponential backoff (`tenacity`). Persistent 429s indicate you're
exceeding Google's Calendar API quota — request a quota increase in Google
Cloud Console if this is expected traffic.
