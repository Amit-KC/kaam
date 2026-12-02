import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.exceptions import AuthenticationError

_password_hash = PasswordHash.recommended()
# Verified against when the email doesn't exist, so response time doesn't reveal registered emails.
_DUMMY_HASH = _password_hash.hash("timing-equaliser-password")

ACCESS_TOKEN_TYPE = "access"
WS_TICKET_TYPE = "ws"


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        _password_hash.verify(password, _DUMMY_HASH)
        return False
    return _password_hash.verify(password, password_hash)


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    """Return (token, expires_in_seconds)."""
    now = datetime.now(UTC)
    expires_in = settings.access_token_expire_minutes * 60
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": ACCESS_TOKEN_TYPE,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "iat", "sub", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Your session expired.", code="token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.", code="invalid_token") from exc
    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise AuthenticationError("Invalid authentication token.", code="invalid_token")
    return payload


def create_ws_ticket(user_id: int) -> tuple[str, int]:
    """Short-lived token for opening the live-updates WebSocket.

    Browsers can't set headers on a WebSocket handshake and the access cookie is httpOnly (and may
    not reach a separately hosted API), so the client exchanges its session for a ticket over a
    normal authenticated request and passes the ticket in the WebSocket URL.
    """
    now = datetime.now(UTC)
    expires_in = settings.ws_ticket_expire_seconds
    payload = {
        "sub": str(user_id),
        "type": WS_TICKET_TYPE,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_in


def decode_ws_ticket(token: str) -> int | None:
    """User id from a valid ticket, or None."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "iat", "sub", "type"]},
        )
        if payload.get("type") != WS_TICKET_TYPE:
            return None
        return int(payload["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError):
        return None


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
