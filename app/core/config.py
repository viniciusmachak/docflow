from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DocFlow AI"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://docflow:docflow@localhost:5432/docflow"

    secret_key: str = Field(default="change-me", min_length=8)
    access_token_expire_minutes: int = 60
    allow_registration: bool = True
    # One-click "Continue as guest": each visitor gets a private temporary account that
    # is deleted, with everything it uploaded or generated, after the session ends.
    guest_login: bool = False
    guest_session_hours: int = Field(default=24, ge=1)

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_timeout_seconds: float = 60.0
    openai_max_retries: int = 2
    # Max LLM calls per user in the last hour (0 = no limit). Admins are exempt.
    # Protects the OpenAI budget when a public demo login is shared.
    ai_calls_per_hour: int = 60
    # Max LLM calls per hour for all guest accounts together (0 = no limit), so opening
    # new guest sessions does not multiply the AI budget.
    guest_ai_calls_per_hour: int = 60

    storage_dir: Path = Path("storage")
    templates_dir: Path = Path("templates")
    max_upload_mb: int = 10

    libreoffice_binary: str = "soffice"
    pdf_conversion_timeout_seconds: int = 60

    agent_max_steps: int = 8

    cors_origins: list[str] = []

    @model_validator(mode="after")
    def check_production_secrets(self) -> "Settings":
        if self.environment == "production" and self.secret_key == "change-me":
            raise ValueError("SECRET_KEY must be set in production")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
