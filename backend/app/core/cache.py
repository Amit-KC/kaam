"""Small Redis JSON cache with version-based invalidation.

Keys are namespaced by a version counter (e.g. ``kaam:catalog:v12:...``). Bumping the counter
invalidates every key in the namespace in O(1); stale keys simply expire via their TTL.
If Redis is unavailable the cache is bypassed and the app keeps working; after a failure Redis
is skipped for a short cool-down so requests don't each pay for a connection timeout.
"""

import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi.encoders import jsonable_encoder
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)

KEY_PREFIX = "kaam"
CATALOG_NAMESPACE = "catalog"
DEFAULT_TTL_SECONDS = 300
FAILURE_COOLDOWN_SECONDS = 30


class Cache:
    def __init__(self, url: str | None) -> None:
        self._redis: Redis | None = (
            Redis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
                health_check_interval=30,
            )
            if url
            else None
        )
        self._skip_until = 0.0

    @property
    def enabled(self) -> bool:
        return self._redis is not None

    def _available(self) -> bool:
        return self._redis is not None and time.monotonic() >= self._skip_until

    def _failed(self, action: str, exc: RedisError) -> None:
        self._skip_until = time.monotonic() + FAILURE_COOLDOWN_SECONDS
        logger.warning(
            "Cache %s failed, bypassing Redis for %ss: %s", action, FAILURE_COOLDOWN_SECONDS, exc
        )

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()

    async def _version(self, namespace: str) -> str:
        assert self._redis is not None
        return await self._redis.get(f"{KEY_PREFIX}:{namespace}:version") or "0"

    async def invalidate(self, namespace: str) -> None:
        if self._redis is None:
            return
        # Always attempted, even during a cool-down: a missed bump would serve stale data later.
        try:
            await self._redis.incr(f"{KEY_PREFIX}:{namespace}:version")
        except RedisError as exc:
            self._failed(f"invalidation of {namespace}", exc)

    async def get_or_set(
        self,
        namespace: str,
        name: str,
        params: dict[str, Any],
        loader: Callable[[], Awaitable[Any]],
        ttl: int = DEFAULT_TTL_SECONDS,
    ) -> tuple[Any, bool]:
        """Return (value, hit). `value` is JSON-compatible."""
        if not self._available():
            return jsonable_encoder(await loader()), False
        assert self._redis is not None

        digest = hashlib.sha1(
            json.dumps(jsonable_encoder(params), sort_keys=True).encode(), usedforsecurity=False
        ).hexdigest()[:16]
        try:
            version = await self._version(namespace)
            key = f"{KEY_PREFIX}:{namespace}:v{version}:{name}:{digest}"
            cached = await self._redis.get(key)
        except RedisError as exc:
            self._failed("read", exc)
            return jsonable_encoder(await loader()), False

        if cached is not None:
            return json.loads(cached), True

        value = jsonable_encoder(await loader())
        try:
            await self._redis.set(key, json.dumps(value), ex=ttl)
        except RedisError as exc:
            self._failed("write", exc)
        return value, False


cache = Cache(settings.redis_url)
