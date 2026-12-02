"""Failed sign-in throttling.

Failures are counted in Redis with a fixed window: per email (stops password guessing against one
account) and, with a higher limit, per client IP (slows spraying across many accounts). Once a
counter reaches its limit, further attempts get 429 until the window expires, even with the right
password. A successful sign-in clears that email's counter.

Only failures count, so people who mistype once aren't penalised. If Redis is unavailable the
throttle fails open: sign-in keeps working, just without the limit.
"""

import hashlib
import logging
import math

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings
from app.core.exceptions import TooManyRequestsError

logger = logging.getLogger(__name__)

PREFIX = "kaam:login-fail"


def _email_key(email: str) -> str:
    # Hashed so raw email addresses aren't stored as Redis keys.
    digest = hashlib.sha256(email.strip().lower().encode()).hexdigest()[:32]
    return f"{PREFIX}:email:{digest}"


def _ip_key(ip: str) -> str:
    return f"{PREFIX}:ip:{ip}"


class LoginThrottle:
    def __init__(self, url: str | None) -> None:
        self._redis: Redis | None = (
            Redis.from_url(
                url, decode_responses=True, socket_connect_timeout=0.5, socket_timeout=0.5
            )
            if url
            else None
        )

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()

    def _keys(self, email: str, ip: str | None) -> list[tuple[str, int]]:
        keys = [(_email_key(email), settings.login_max_failures)]
        if ip:
            keys.append((_ip_key(ip), settings.login_max_failures_per_ip))
        return keys

    async def check(self, email: str, ip: str | None) -> None:
        """Raise 429 if this email or IP has used up its failed attempts."""
        if self._redis is None:
            return
        keys = self._keys(email, ip)
        try:
            counts = await self._redis.mget([k for k, _ in keys])
            blocked = [
                k for (k, limit), n in zip(keys, counts, strict=True) if int(n or 0) >= limit
            ]
            if not blocked:
                return
            ttl = max([await self._redis.ttl(k) for k in blocked])
        except RedisError as exc:
            logger.warning("Login throttle unavailable, allowing attempt: %s", exc)
            return
        retry_after = ttl if ttl > 0 else settings.login_failure_window_seconds
        minutes = math.ceil(retry_after / 60)
        logger.info("Sign-in throttled for %ss", retry_after)
        raise TooManyRequestsError(
            f"Too many sign-in attempts. Try again in {minutes} "
            f"{'minute' if minutes == 1 else 'minutes'}.",
            retry_after=retry_after,
        )

    async def record_failure(self, email: str, ip: str | None) -> None:
        if self._redis is None:
            return
        try:
            async with self._redis.pipeline(transaction=True) as pipe:
                for key, _ in self._keys(email, ip):
                    pipe.incr(key)
                    # The window starts at the first failure and isn't extended by later ones.
                    pipe.expire(key, settings.login_failure_window_seconds, nx=True)
                await pipe.execute()
        except RedisError as exc:
            logger.warning("Couldn't record failed sign-in: %s", exc)

    async def reset(self, email: str) -> None:
        if self._redis is None:
            return
        try:
            await self._redis.delete(_email_key(email))
        except RedisError as exc:
            logger.warning("Couldn't reset sign-in counter: %s", exc)


login_throttle = LoginThrottle(settings.redis_url)
