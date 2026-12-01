from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.schemas.auth import RegisterRequest
from app.schemas.booking import BookingCreate, format_booking_ref
from app.schemas.catalog import ServiceCreate, ServiceUpdate
from app.schemas.common import Page

# ---- security ------------------------------------------------------------------------------


def test_password_hash_roundtrip() -> None:
    hashed = hash_password("correct horse")
    assert hashed != "correct horse"
    assert verify_password("correct horse", hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password("anything", None)  # unknown user still costs a hash check


def test_access_token_roundtrip() -> None:
    token, expires_in = create_access_token(42, "ADMIN")
    payload = decode_access_token(token)
    assert payload["sub"] == "42"
    assert payload["role"] == "ADMIN"
    assert expires_in == settings.access_token_expire_minutes * 60


def _encode(**overrides) -> str:
    now = datetime.now(UTC)
    payload = {"sub": "1", "type": "access", "iat": now, "exp": now + timedelta(minutes=5)}
    payload.update(overrides)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


@pytest.mark.parametrize(
    ("token", "code"),
    [
        (_encode(exp=datetime.now(UTC) - timedelta(seconds=1)), "token_expired"),
        (_encode(type="refresh"), "invalid_token"),
        (
            jwt.encode(
                {"sub": "1", "type": "access", "iat": 0, "exp": 9999999999},
                "a-different-secret-key-also-32-bytes-long",
                algorithm="HS256",
            ),
            "invalid_token",
        ),
        ("not-a-jwt", "invalid_token"),
    ],
)
def test_bad_access_tokens(token: str, code: str) -> None:
    with pytest.raises(AuthenticationError) as exc:
        decode_access_token(token)
    assert exc.value.code == code


def test_refresh_token_hash_is_stable_sha256() -> None:
    assert hash_refresh_token("abc") == hash_refresh_token("abc")
    assert len(hash_refresh_token("abc")) == 64


# ---- schemas -------------------------------------------------------------------------------


def test_register_normalises_email_and_phone() -> None:
    data = RegisterRequest(
        email="  Sita@Example.COM ", full_name="  Sita Gurung ", phone="980-111 2233",
        password="long-enough",
    )  # fmt: skip
    assert data.email == "sita@example.com"
    assert data.full_name == "Sita Gurung"
    assert data.phone == "9801112233"


@pytest.mark.parametrize("phone", ["12345", "9512345678", "98012345678", "abcdefghij"])
def test_register_rejects_bad_phone(phone: str) -> None:
    with pytest.raises(ValidationError, match="mobile number"):
        RegisterRequest(email="a@b.co", full_name="Sita", phone=phone, password="long-enough")


def test_register_blank_phone_becomes_none() -> None:
    data = RegisterRequest(email="a@b.co", full_name="Sita", phone="  ", password="12345678")
    assert data.phone is None


def test_register_short_password_rejected() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@b.co", full_name="Sita", password="short")


def _service(**overrides) -> dict:
    base = {"name": "Tank cleaning", "category_id": 1, "price": 2000, "duration_minutes": 120}
    return {**base, **overrides}


def test_service_create_cleans_included_items() -> None:
    data = ServiceCreate(**_service(included=[" Drain ", "", "  ", "Scrub"]))
    assert data.included == ["Drain", "Scrub"]


@pytest.mark.parametrize(
    ("overrides", "fragment"),
    [
        ({"duration_minutes": 50}, "multiple of 15"),
        ({"duration_minutes": 600}, "working day"),
        ({"price": 99}, "greater than or equal"),
        ({"price": Decimal("150.555")}, "decimal places"),
        ({"name": "ab"}, "at least 3"),
    ],
)
def test_service_create_validation(overrides: dict, fragment: str) -> None:
    with pytest.raises(ValidationError, match=fragment):
        ServiceCreate(**_service(**overrides))


def test_service_update_rejects_explicit_null_but_allows_omission() -> None:
    assert ServiceUpdate(price=2500).model_dump(exclude_unset=True) == {"price": Decimal(2500)}
    with pytest.raises(ValidationError, match="can't be null"):
        ServiceUpdate(name=None)


def test_booking_create_requires_timezone() -> None:
    with pytest.raises(ValidationError, match="timezone"):
        BookingCreate(
            service_id=1, area_id=1, scheduled_start="2026-12-03T10:00:00", address_line="House 1"
        )


def test_booking_reference_format() -> None:
    assert format_booking_ref(7) == "BK-0007"
    assert format_booking_ref(12345) == "BK-12345"


def test_page_build_counts_pages() -> None:
    assert Page.build([], 0, 1, 20).pages == 0
    assert Page.build([1], 41, 3, 20).pages == 3
