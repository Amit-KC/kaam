import pytest
from pydantic import ValidationError

from app.core.config import Settings, normalize_database_url


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        # Neon's default connection string.
        (
            "postgresql://kaam:s3cret@ep-cool-name-123.ap-southeast-1.aws.neon.tech/neondb"
            "?sslmode=require&channel_binding=require",
            "postgresql+asyncpg://kaam:s3cret@ep-cool-name-123.ap-southeast-1.aws.neon.tech/neondb"
            "?ssl=require",
        ),
        # Heroku/Render style scheme.
        (
            "postgres://u:p@db.example.com:5432/app",
            "postgresql+asyncpg://u:p@db.example.com:5432/app",
        ),
        # Already in the right form: unchanged.
        (
            "postgresql+asyncpg://kaam:kaam@localhost:5433/kaam",
            "postgresql+asyncpg://kaam:kaam@localhost:5433/kaam",
        ),
        # Other options survive.
        (
            "postgresql://u:p@h/db?sslmode=verify-full&application_name=kaam",
            "postgresql+asyncpg://u:p@h/db?ssl=verify-full&application_name=kaam",
        ),
        # Percent-encoded passwords are left alone.
        ("postgresql://u:p%40ss@h/db", "postgresql+asyncpg://u:p%40ss@h/db"),
        # Not Postgres: untouched.
        ("sqlite+aiosqlite:///./test.db", "sqlite+aiosqlite:///./test.db"),
    ],
)
def test_normalize_database_url(given: str, expected: str) -> None:
    assert normalize_database_url(given) == expected


def test_settings_apply_the_normalisation() -> None:
    s = Settings(database_url="postgres://u:p@h/db?sslmode=require", _env_file=None)
    assert s.database_url == "postgresql+asyncpg://u:p@h/db?ssl=require"


@pytest.mark.parametrize(("raw", "value"), [("TRUE", "true"), (" refresh ", "refresh")])
def test_seed_mode_is_case_insensitive(raw: str, value: str) -> None:
    assert Settings(seed_demo_data=raw, _env_file=None).seed_demo_data == value


def test_seed_mode_rejects_unknown_values() -> None:
    with pytest.raises(ValidationError):
        Settings(seed_demo_data="sometimes", _env_file=None)


def test_production_requires_a_real_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(environment="production", jwt_secret_key="change-me-in-production", _env_file=None)
