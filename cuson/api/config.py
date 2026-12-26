"""Configuration for the PostgreSQL-backed API."""

from __future__ import annotations

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    jwt_issuer: str = "cuson"
    jwt_audience: str = "cuson-api"
    access_token_minutes: int = 20
    max_request_bytes: int = 3 * 1024 * 1024
    login_window_seconds: int = 900
    login_max_attempts: int = 8

    @classmethod
    def from_environment(cls) -> "Settings":
        database_url = os.getenv("CUSON_DATABASE_URL", "").strip()
        jwt_secret = os.getenv("CUSON_JWT_SECRET", "")
        if not database_url:
            raise RuntimeError("CUSON_DATABASE_URL must be configured for the API")
        if not database_url.startswith("postgresql+psycopg://"):
            raise RuntimeError("CUSON_DATABASE_URL must use postgresql+psycopg://")
        if len(jwt_secret) < 32:
            raise RuntimeError("CUSON_JWT_SECRET must contain at least 32 characters")
        try:
            token_minutes = int(os.getenv("CUSON_ACCESS_TOKEN_MINUTES", "20"))
            login_window = int(os.getenv("CUSON_LOGIN_WINDOW_SECONDS", "900"))
            login_attempts = int(os.getenv("CUSON_LOGIN_MAX_ATTEMPTS", "8"))
        except ValueError as exc:
            raise RuntimeError("CUSON numeric security settings must be integers") from exc
        if not 5 <= token_minutes <= 60:
            raise RuntimeError("CUSON_ACCESS_TOKEN_MINUTES must be between 5 and 60")
        if not 60 <= login_window <= 3600:
            raise RuntimeError("CUSON_LOGIN_WINDOW_SECONDS must be between 60 and 3600")
        if not 3 <= login_attempts <= 20:
            raise RuntimeError("CUSON_LOGIN_MAX_ATTEMPTS must be between 3 and 20")
        return cls(
            database_url=database_url,
            jwt_secret=jwt_secret,
            jwt_issuer=os.getenv("CUSON_JWT_ISSUER", "cuson"),
            jwt_audience=os.getenv("CUSON_JWT_AUDIENCE", "cuson-api"),
            access_token_minutes=token_minutes,
            login_window_seconds=login_window,
            login_max_attempts=login_attempts,
        )


def get_settings() -> Settings:
    """Load settings when the API or migration command is started."""
    return Settings.from_environment()
