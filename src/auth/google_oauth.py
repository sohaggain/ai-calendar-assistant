"""
Google OAuth2 credential management for Calendar + Gmail API access.

Flow:
1. First-time setup: run `python scripts/setup_google_oauth.py` locally.
   This opens a browser consent screen and stores a refresh token at
   `config/token.json` (path configurable via GOOGLE_TOKEN_PATH).
2. At runtime, `get_credentials()` loads the stored token and silently
   refreshes the access token using the refresh token when expired.

SECURITY NOTE: token.json contains a long-lived refresh token and must
NEVER be committed to version control. It is explicitly listed in
.gitignore. In production, replace file-based storage with a secrets
manager (AWS Secrets Manager, GCP Secret Manager, HashiCorp Vault).
"""

import os

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from src.config import get_settings
from src.utils.logger import get_logger

logger = get_logger(__name__)

SCOPES: list[str] = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/gmail.send",
]


class GoogleAuthError(Exception):
    pass


def get_credentials() -> Credentials:
    """Load and, if necessary, refresh stored OAuth2 credentials."""
    settings = get_settings()
    token_path = settings.google_token_path

    if not os.path.exists(token_path):
        raise GoogleAuthError(
            f"No stored Google credentials found at '{token_path}'. "
            "Run `python scripts/setup_google_oauth.py` first."
        )

    creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _persist_credentials(creds, token_path)
        except RefreshError as exc:
            raise GoogleAuthError(
                "Stored Google refresh token is invalid or revoked. "
                "Re-run the OAuth setup script."
            ) from exc

    if not creds or not creds.valid:
        raise GoogleAuthError("Google credentials are invalid. Re-run OAuth setup.")

    return creds


def run_local_oauth_flow(client_config: dict, token_path: str) -> Credentials:
    """Interactive, one-time OAuth consent flow. Intended for local use only."""
    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    creds = flow.run_local_server(port=0)
    _persist_credentials(creds, token_path)
    logger.info("Google OAuth credentials saved to %s", token_path)
    return creds


def _persist_credentials(creds: Credentials, token_path: str) -> None:
    os.makedirs(os.path.dirname(token_path) or ".", exist_ok=True)
    with open(token_path, "w", encoding="utf-8") as f:
        f.write(creds.to_json())
    os.chmod(token_path, 0o600)
