"""
One-time interactive setup script to authorize this application against
your Google account and store a refresh token locally.

Usage:
    python scripts/setup_google_oauth.py

Prerequisites:
    1. Create OAuth 2.0 Client credentials (type: Desktop app) in Google
       Cloud Console with the Calendar API and Gmail API enabled.
    2. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in your .env file
       (or export them as environment variables).

This will open a browser window for you to grant consent, then save the
resulting token to the path configured by GOOGLE_TOKEN_PATH
(default: config/token.json). That file is gitignored — never commit it.
"""

import sys

sys.path.insert(0, ".")  # allow running from project root

from src.auth.google_oauth import run_local_oauth_flow
from src.config import get_settings


def main():
    settings = get_settings()

    if not settings.google_client_id or not settings.google_client_secret:
        print("ERROR: GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be set in .env")
        sys.exit(1)

    client_config = {
        "installed": {
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uris": ["http://localhost"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }

    print("Opening browser for Google consent...")
    run_local_oauth_flow(client_config, settings.google_token_path)
    print(f"Success. Credentials saved to {settings.google_token_path}")


if __name__ == "__main__":
    main()
