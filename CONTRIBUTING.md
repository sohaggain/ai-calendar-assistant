# Contributing

Thanks for your interest in improving AI Calendar Assistant.

## Development setup

```bash
git clone https://github.com/sohaggain/ai-calendar-assistant.git
cd ai-calendar-assistant
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in your own credentials
```

## Running tests

```bash
pytest tests/ -v --cov=src
```

## Code style

- Follow PEP 8; type hints are required on new functions.
- Keep business logic in `src/agent` and `src/services`, transport concerns
  in `src/main.py` — this keeps the workflow testable without a live API.
- No secrets, tokens, or credentials in commits. `.env`, `config/token.json`,
  and `config/contacts.json` are gitignored — use the `.example` variants.

## Pull requests

1. Create a feature branch from `main`.
2. Add or update tests for any behavior change.
3. Ensure `pytest` passes and update `CHANGELOG.md`.
4. Open a PR with a clear description of the change and why it's needed.
