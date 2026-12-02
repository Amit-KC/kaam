import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ConflictError, PermissionDeniedError
from app.core.rate_limit import login_throttle
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models import RefreshToken, User, UserRole
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest
from app.schemas.user import UserUpdate

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    expires_in: int
    refresh_token: str
    refresh_expires_at: datetime


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.tokens = RefreshTokenRepository(session)

    async def register(self, data: RegisterRequest) -> tuple[User, TokenPair]:
        if await self.users.email_exists(data.email):
            raise ConflictError("An account with this email already exists.", code="email_taken")

        password_hash = await run_in_threadpool(hash_password, data.password)
        user = self.users.add(
            User(
                email=data.email,
                full_name=data.full_name,
                phone=data.phone,
                password_hash=password_hash,
                role=UserRole.CUSTOMER,
            )
        )
        try:
            await self.session.flush()
        except IntegrityError as exc:  # lost a race with a concurrent registration
            await self.session.rollback()
            raise ConflictError(
                "An account with this email already exists.", code="email_taken"
            ) from exc

        tokens = await self._issue_tokens(user)
        await self.session.commit()
        logger.info("User registered id=%s", user.id)
        return user, tokens

    async def login(
        self, email: str, password: str, client_ip: str | None = None
    ) -> tuple[User, TokenPair]:
        await login_throttle.check(email, client_ip)
        try:
            user = await self.authenticate(email, password)
        except AuthenticationError:
            await login_throttle.record_failure(email, client_ip)
            raise
        await login_throttle.reset(email)
        tokens = await self._issue_tokens(user)
        await self.session.commit()
        logger.info("User logged in id=%s", user.id)
        return user, tokens

    async def authenticate(self, email: str, password: str) -> User:
        user = await self.users.get_by_email(email)
        valid = await run_in_threadpool(
            verify_password, password, user.password_hash if user else None
        )
        if user is None or not valid:
            logger.info("Failed login attempt")
            raise AuthenticationError(
                "That email and password don't match.", code="invalid_credentials"
            )
        if not user.is_active:
            raise PermissionDeniedError("This account is disabled.", code="account_disabled")
        return user

    async def refresh(self, raw_token: str | None) -> tuple[User, TokenPair]:
        if not raw_token:
            raise AuthenticationError("No refresh token.", code="refresh_token_missing")

        now = datetime.now(UTC)
        stored = await self.tokens.get_by_hash_for_update(hash_refresh_token(raw_token))
        if stored is None:
            raise AuthenticationError("Invalid refresh token.", code="refresh_token_invalid")

        if stored.revoked_at is not None:
            # A rotated token was presented again: assume it leaked and end the whole session.
            await self.tokens.revoke_family(stored.family_id, now)
            await self.session.commit()
            logger.warning("Refresh token reuse detected user_id=%s", stored.user_id)
            raise AuthenticationError("Invalid refresh token.", code="refresh_token_invalid")

        if stored.expires_at <= now:
            raise AuthenticationError("Your session expired.", code="refresh_token_expired")

        user = await self.users.get(stored.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Invalid refresh token.", code="refresh_token_invalid")

        stored.revoked_at = now
        tokens = await self._issue_tokens(user, family_id=stored.family_id)
        await self.session.commit()
        return user, tokens

    async def logout(self, raw_token: str | None) -> None:
        if not raw_token:
            return
        stored = await self.tokens.get_by_hash_for_update(hash_refresh_token(raw_token))
        if stored is not None:
            await self.tokens.revoke_family(stored.family_id, datetime.now(UTC))
            await self.session.commit()

    async def update_profile(self, user: User, data: UserUpdate) -> User:
        for field, value in data.model_dump(exclude_unset=True).items():
            if field == "full_name" and value is None:
                continue
            setattr(user, field, value)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def _issue_tokens(self, user: User, family_id: uuid.UUID | None = None) -> TokenPair:
        now = datetime.now(UTC)
        access_token, expires_in = create_access_token(user.id, user.role.value)
        raw_refresh = generate_refresh_token()
        expires_at = now + timedelta(days=settings.refresh_token_expire_days)
        self.tokens.add(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_refresh_token(raw_refresh),
                family_id=family_id or uuid.uuid4(),
                expires_at=expires_at,
            )
        )
        await self.tokens.delete_expired_for_user(user.id, now)
        return TokenPair(access_token, expires_in, raw_refresh, expires_at)
