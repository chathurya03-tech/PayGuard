"""LedgerPilot backend configuration."""
from __future__ import annotations

import sys
from functools import lru_cache
from typing import Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = "postgresql+psycopg://ledgerpilot:ledgerpilot@localhost:5432/ledgerpilot"
    TEST_DATABASE_URL: str = "postgresql+psycopg://ledgerpilot:ledgerpilot@localhost:5432/ledgerpilot_test"

    # Auth
    JWT_SECRET: str = "change-me-to-a-long-random-string-at-least-32-chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173"

    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = ""
    OPENAI_TIMEOUT_SECONDS: int = 45
    OPENAI_MAX_RETRIES: int = 2

    # Assistant
    ASSISTANT_MAX_TOOL_ITERATIONS: int = 6
    ASSISTANT_MAX_TOOL_CALLS: int = 12
    ASSISTANT_HISTORY_MESSAGES: int = 20
    ASSISTANT_RATE_LIMIT_PER_MINUTE: int = 20

    @field_validator("APP_ENV")
    @classmethod
    def validate_app_env(cls, v: str) -> str:
        if v not in ("development", "test", "production"):
            raise ValueError(f"APP_ENV must be development, test, or production, got {v}")
        return v

    def validate_production_settings(self) -> None:
        """Fail fast in production if JWT_SECRET is insecure."""
        if self.APP_ENV == "production":
            if len(self.JWT_SECRET) < 32:
                print("FATAL: JWT_SECRET must be at least 32 characters in production", file=sys.stderr)
                sys.exit(1)
            if self.JWT_SECRET == "change-me-to-a-long-random-string-at-least-32-chars":
                print("FATAL: JWT_SECRET must not be the example value in production", file=sys.stderr)
                sys.exit(1)

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def assistant_configured(self) -> bool:
        return bool(self.OPENAI_API_KEY and self.OPENAI_MODEL)


@lru_cache
def get_settings() -> Settings:
    return Settings()
