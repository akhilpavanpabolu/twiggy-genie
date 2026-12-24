"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = Field(
        default=f"sqlite:///{ROOT_DIR / 'backend' / 'twiggy_genie.db'}"
    )
    GEMINI_API_KEY: Optional[str] = Field(default=None)
    LLM_MODEL: str = Field(default="gemini-3.5-flash-lite")
    JWT_SECRET: str = Field(default="dev-only-insecure-secret-change-in-production")
    TOKEN_EXPIRY_MINUTES: int = Field(default=1440, ge=5)
    CONFIRMATION_EXPIRY_MINUTES: int = Field(default=10, ge=1, le=60)
    ALLOW_EVAL_TOKEN: bool = Field(default=True)
    EVAL_TOKEN_ADMIN_KEY: Optional[str] = Field(default=None)

    FRONTEND_URL: str = Field(default="http://localhost:3000")
    BACKEND_URL: str = Field(default="http://localhost:8000")

    DELIVERY_SPEED_KMPH: float = Field(default=25.0, gt=1.0)
    DELIVERY_BASE_FEE: float = Field(default=30.0, ge=0.0)
    DEFAULT_FALLBACK_TRAVEL_MINUTES: int = Field(default=15, ge=1)
    ENVIRONMENT: str = Field(default="development")

    # Order simulator tick interval in seconds (short for responsive demos/tests)
    ORDER_SIMULATOR_INTERVAL_SECONDS: float = Field(default=5.0, gt=0.1)
    ENABLE_ORDER_SIMULATOR: bool = Field(default=True)

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        url = v.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg2://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        allowed = {"development", "test", "staging", "production"}
        if v.lower() not in allowed:
            raise ValueError(f"ENVIRONMENT must be one of {allowed}, got '{v}'")
        return v.lower()

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.ENVIRONMENT == "production":
        if settings.JWT_SECRET.startswith("dev-only-") or settings.JWT_SECRET == "change-me-to-a-secure-random-secret":
            raise RuntimeError(
                "JWT_SECRET must be set to a secure value in production environment."
            )
        if settings.is_sqlite:
            raise RuntimeError(
                "SQLite cannot be used in production. Set DATABASE_URL to a PostgreSQL connection string."
            )
    return settings
