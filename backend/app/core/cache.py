"""Small Redis JSON cache with version-based invalidation.

Keys are namespaced by a version counter (e.g. ``kaam:catalog:v12:...``). Bumping the counter
invalidates every key in the namespace in O(1); stale keys simply expire via their TTL.
If Redis is unavailable the cache is bypassed and the app keeps working.
"""

import hashlib
import json
import logging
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

    @property
    def enabled(self) -> bool:
        return self._redis is not None

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()

    async def _version(self, namespace: str) -> str:
        assert self._redis is not None
        return await self._redis.get(f"{KEY_PREFIX}:{namespace}:version") or "0"

    async def invalidate(self, namespace: str) -> None:
        if self._redis is None:
            return
        try:
            await self._redis.incr(f"{KEY_PREFIX}:{namespace}:version")
        except RedisError as exc:
            logger.warning("Cache invalidation failed for %s: %s", namespace, exc)

    async def get_or_set(
        self,
        namespace: str,
        name: str,
        params: dict[str, Any],
        loader: Callable[[], Awaitable[Any]],
        ttl: int = DEFAULT_TTL_SECONDS,
    ) -> tuple[Any, bool]:
        """Return (value, hit). `value` is JSON-compatible."""
        if self._redis is None:
            return jsonable_encoder(await loader()), False

        digest = hashlib.sha1(
            json.dumps(jsonable_encoder(params), sort_keys=True).encode(), usedforsecurity=False
        ).hexdigest()[:16]
        try:
            version = await self._version(namespace)
            key = f"{KEY_PREFIX}:{namespace}:v{version}:{name}:{digest}"
            cached = await self._redis.get(key)
        except RedisError as exc:
            logger.warning("Cache read failed, bypassing: %s", exc)
            return jsonable_encoder(await loader()), False

        if cached is not None:
            return json.loads(cached), True

        value = jsonable_encoder(await loader())
        try:
            await self._redis.set(key, json.dumps(value), ex=ttl)
        except RedisError as exc:
            logger.warning("Cache write failed: %s", exc)
        return value, False


cache = Cache(settings.redis_url)
