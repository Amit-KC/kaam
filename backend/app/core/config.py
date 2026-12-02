from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me-in-production"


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

    # Single-use-style ticket that authorises opening the live-updates WebSocket.
    ws_ticket_expire_seconds: int = Field(default=60, ge=5)

    seed_demo_data: bool = False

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
