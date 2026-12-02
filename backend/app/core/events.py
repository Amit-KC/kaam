"""Live booking updates for WebSocket clients.

Each API process keeps its connected sockets in memory. Publishing an event delivers it to local
sockets straight away and also sends it over Redis pub/sub, so sockets held by other API processes
(several workers, several containers) get it too. Each process tags its messages with an origin id
and skips its own when they come back from Redis.

Without Redis, delivery still works within a single process. Who receives what is decided here,
not by the client: admins get every booking event, customers only events for their own bookings.
"""

import asyncio
import contextlib
import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)

CHANNEL = "kaam:events:bookings"
QUEUE_SIZE = 100


@dataclass(eq=False)
class Subscriber:
    user_id: int
    is_admin: bool
    queue: asyncio.Queue[dict[str, Any]] = field(
        default_factory=lambda: asyncio.Queue(maxsize=QUEUE_SIZE)
    )

    def wants(self, event: dict[str, Any]) -> bool:
        return self.is_admin or event.get("customer_id") == self.user_id


def public_view(event: dict[str, Any]) -> dict[str, Any]:
    """What a client sees: routing fields stay on the server."""
    return {k: v for k, v in event.items() if k not in {"customer_id", "origin"}}


class EventHub:
    def __init__(self, url: str | None) -> None:
        self._url = url
        self._redis: Redis | None = None
        self._subscribers: set[Subscriber] = set()
        self._origin = uuid.uuid4().hex
        self._listener: asyncio.Task[None] | None = None

    def _client(self) -> Redis | None:
        if self._url and self._redis is None:
            self._redis = Redis.from_url(
                self._url, decode_responses=True, socket_connect_timeout=0.5
            )
        return self._redis

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    def subscribe(self, user_id: int, is_admin: bool) -> Subscriber:
        subscriber = Subscriber(user_id=user_id, is_admin=is_admin)
        self._subscribers.add(subscriber)
        self._ensure_listener()
        return subscriber

    def unsubscribe(self, subscriber: Subscriber) -> None:
        self._subscribers.discard(subscriber)

    async def publish(self, event: dict[str, Any]) -> None:
        self._deliver(event)
        redis = self._client()
        if redis is None:
            return
        try:
            await redis.publish(CHANNEL, json.dumps({**event, "origin": self._origin}))
        except RedisError as exc:
            logger.warning("Couldn't relay booking event to other API processes: %s", exc)

    def _deliver(self, event: dict[str, Any]) -> None:
        for subscriber in list(self._subscribers):
            if not subscriber.wants(event):
                continue
            try:
                subscriber.queue.put_nowait(event)
            except asyncio.QueueFull:
                # A stalled client shouldn't hold up everyone else; it refetches on reconnect.
                logger.warning("Dropping booking event for slow subscriber user_id=%s",
                               subscriber.user_id)  # fmt: skip

    def _ensure_listener(self) -> None:
        if self._client() is None or (self._listener and not self._listener.done()):
            return
        self._listener = asyncio.create_task(self._listen(), name="booking-events-listener")

    async def _listen(self) -> None:
        delay = 1.0
        while True:
            redis = self._client()
            assert redis is not None
            pubsub = redis.pubsub()
            try:
                await pubsub.subscribe(CHANNEL)
                delay = 1.0
                async for message in pubsub.listen():
                    if message.get("type") != "message":
                        continue
                    event = json.loads(message["data"])
                    if event.get("origin") != self._origin:
                        self._deliver(event)
            except asyncio.CancelledError:
                raise
            except (RedisError, OSError, ValueError) as exc:
                logger.warning("Booking events listener lost Redis, retry in %ss: %s", delay, exc)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30.0)
            finally:
                with contextlib.suppress(Exception):
                    await pubsub.aclose()

    async def close(self) -> None:
        if self._listener:
            self._listener.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._listener
        if self._redis is not None:
            await self._redis.aclose()


event_hub = EventHub(settings.redis_url)


def booking_event(kind: str, *, booking_id: int, reference: str, status: str, customer_id: int,
                  service: str) -> dict[str, Any]:  # fmt: skip
    return {
        "type": "booking.updated",
        "kind": kind,  # created | status_changed | cancelled
        "booking_id": booking_id,
        "reference": reference,
        "status": status,
        "service": service,
        "customer_id": customer_id,
    }
