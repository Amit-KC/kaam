from functools import lru_cache
from typing import Literal, Self
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me-in-production"


def normalize_database_url(url: str) -> str:
    """Accept the plain Postgres URLs hosting providers hand out.

    Neon, Render, and others give `postgres://` or `postgresql://` URLs with libpq options such as
    `?sslmode=require&channel_binding=require`. SQLAlchemy's async driver needs the
    `postgresql+asyncpg` scheme and asyncpg's own `ssl` option, and rejects `channel_binding`.
    """
    parts = urlsplit(url)
    if parts.scheme not in {"postgres", "postgresql", "postgresql+asyncpg"}:
        return url
    query = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key == "sslmode":
            query.append(("ssl", value))
        elif key != "channel_binding":
            query.append((key, value))
    return urlunsplit(parts._replace(scheme="postgresql+asyncpg", query=urlencode(query)))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Kaam API"
    environment: Literal["local", "test", "production"] = "local"
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+asyncpg://kaam:kaam@localhost:5433/kaam"
    redis_url: str | None = "redis://localhost:6379/0"

    jwt_secret_key: str = Field(default=DEFAULT_JWT_SECRET, min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1)
    refresh_token_expire_days: int = Field(default=7, ge=1)

    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None

    cors_origins: str = "http://localhost:3000"

    timezone: str = "Asia/Kathmandu"
    # Technician working day (local time) and slot granularity for booking start times.
    work_day_start_hour: int = 9
    work_day_end_hour: int = 18
    slot_interval_minutes: int = 60
    booking_horizon_days: int = 30
    # Earliest a slot can start, measured from now.
    booking_min_notice_minutes: int = 60

    # Failed sign-ins allowed per window before further attempts get 429. Counted per email (the
    # main guard against password guessing) and, more generously, per client IP.
    login_max_failures: int = Field(default=5, ge=1)
    login_max_failures_per_ip: int = Field(default=30, ge=1)
    login_failure_window_seconds: int = Field(default=900, ge=1)

    # Lifetime of the short-lived ticket that authorises opening the live-updates WebSocket.
    ws_ticket_expire_seconds: int = Field(default=60, ge=5)

    # Read by scripts/start.sh at container start: "true" seeds an empty database, "refresh" also
    # reseeds once the demo bookings have all gone into the past.
    seed_demo_data: Literal["false", "true", "refresh"] = "false"

    @field_validator("database_url", mode="after")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        return normalize_database_url(value)

    @field_validator("seed_demo_data", mode="before")
    @classmethod
    def _lowercase(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("cookie_domain", "redis_url", mode="before")
    @classmethod
    def _empty_to_none(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def _check_production(self) -> Self:
        if self.environment == "production" and self.jwt_secret_key == DEFAULT_JWT_SECRET:
            raise ValueError("JWT_SECRET_KEY must be set in production")
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SAMESITE=none requires COOKIE_SECURE=true")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
