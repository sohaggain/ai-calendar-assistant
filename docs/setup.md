# Setup Guide

## Prerequisites

- Python 3.12+
- A Google Cloud project with the **Calendar API** and **Gmail API** enabled
  (Gmail API scope is requested but SMTP is used by default — see below)
- An Anthropic API key (or OpenAI API key)
- An SMTP account for sending confirmation emails (Gmail App Password,
  SendGrid, Postmark, Amazon SES SMTP, etc.) — optional but recommended

## 1. Clone and install

```bash
git clone https://github.com/sohaggain/ai-calendar-assistant.git
cd ai-calendar-assistant
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Configure environment variables

```bash
cp .env.example .env
```

Fill in at minimum:
- `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY` + `LLM_PROVIDER=openai`)
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`
- `API_KEY` — any long random string used to authenticate calls to this service
- `SMTP_*` values — optional; without them the calendar invite still emails
  the attendee, but the organizer confirmation email is skipped

## 3. Create Google OAuth credentials

1. Go to [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials).
2. Create an **OAuth client ID** of type **Desktop app**.
3. Copy the Client ID and Client Secret into `.env`.
4. Enable the **Google Calendar API** for the project.

## 4. Authorize the app (one-time)

```bash
python scripts/setup_google_oauth.py
```

This opens a browser consent screen and saves a refresh token to
`config/token.json` (gitignored — never commit this file).

## 5. Set up the contact book

```bash
cp config/contacts.example.json config/contacts.json
```

Edit `config/contacts.json` with real name → email mappings.

## 6. Run the API

```bash
uvicorn src.main:app --reload
```

Visit `http://localhost:8000/docs` for interactive Swagger API docs.

## 7. Try it

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "x-api-key: <your API_KEY from .env>" \
  -d '{"message": "Book a 30-minute meeting with John tomorrow."}'
```

Reply with the returned `session_id` to confirm:

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "x-api-key: <your API_KEY>" \
  -d '{"message": "yes", "session_id": "<session_id from previous response>"}'
```
