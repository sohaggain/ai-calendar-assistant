"""
Centralized application configuration.

All configuration is loaded from environment variables (see .env.example).
Never hardcode credentials here.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    app_name: str = "AI Calendar Assistant"
    environment: str = Field(default="development")  # development | staging | production
    log_level: str = Field(default="INFO")
    api_key: str | None = Field(default=None, description="Static API key required for calling this service")

    # --- LLM Provider ---
    llm_provider: str = Field(default="anthropic")  # anthropic | openai
    anthropic_api_key: str | None = Field(default=None)
    anthropic_model: str = Field(default="claude-sonnet-4-6")
    openai_api_key: str | None = Field(default=None)
    openai_model: str = Field(default="gpt-4o-mini")

    # --- Google Calendar / OAuth ---
    google_client_id: str | None = Field(default=None)
    google_client_secret: str | None = Field(default=None)
    google_redirect_uri: str = Field(default="http://localhost:8000/auth/google/callback")
    google_token_path: str = Field(default="config/token.json")
    google_calendar_id: str = Field(default="primary")
    organizer_timezone: str = Field(default="Asia/Dhaka")

    # --- Email (SMTP fallback / confirmation email) ---
    smtp_host: str | None = Field(default=None)
    smtp_port: int = Field(default=587)
    smtp_username: str | None = Field(default=None)
    smtp_password: str | None = Field(default=None)
    smtp_from_address: str | None = Field(default=None)
    smtp_use_tls: bool = Field(default=True)

    # --- Business logic ---
    working_hours_start: int = Field(default=9)   # 24h format
    working_hours_end: int = Field(default=18)
    default_meeting_duration_minutes: int = Field(default=30)
    session_ttl_seconds: int = Field(default=900)  # confirmation session expiry

    # --- Contacts store ---
    contacts_file: str = Field(default="config/contacts.json")


@lru_cache
def get_settings() -> Settings:
    return Settings()
