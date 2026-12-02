import asyncio
import contextlib

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.api.deps import CurrentUser
from app.core.events import event_hub, public_view
from app.core.security import create_ws_ticket, decode_ws_ticket
from app.db.session import SessionLocal
from app.models import User
from app.schemas.common import error_responses
from app.schemas.live import WsTicket

router = APIRouter(tags=["live updates"])

# Proxies close idle connections; a ping every 25s keeps the socket open and lets clients notice
# a dead connection.
PING_INTERVAL_SECONDS = 25


@router.post(
    "/auth/ws-ticket",
    response_model=WsTicket,
    summary="Get a short-lived ticket for the live-updates WebSocket",
    description="Pass it as `?ticket=` when opening `/api/v1/ws/bookings`.",
    responses=error_responses(401),
)
async def ws_ticket(user: CurrentUser):
    ticket, expires_in = create_ws_ticket(user.id)
    return WsTicket(ticket=ticket, expires_in=expires_in)


async def _user_for_ticket(ticket: str | None) -> User | None:
    user_id = decode_ws_ticket(ticket) if ticket else None
    if user_id is None:
        return None
    # A short session just for the lookup; the socket can stay open for hours.
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
    return user if user is not None and user.is_active else None


@router.websocket("/ws/bookings")
async def booking_updates(websocket: WebSocket, ticket: str | None = None):
    """Push booking changes as they happen.

    Messages are JSON: `{"type": "booking.updated", "kind", "booking_id", "reference", "status",
    "service"}`, plus `{"type": "ping"}` keep-alives. Customers only receive their own bookings.
    """
    user = await _user_for_ticket(ticket)
    if user is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid ticket")
        return

    await websocket.accept()
    subscriber = event_hub.subscribe(user.id, user.is_admin)

    async def send_events() -> None:
        while True:
            try:
                event = await asyncio.wait_for(subscriber.queue.get(), PING_INTERVAL_SECONDS)
            except TimeoutError:
                await websocket.send_json({"type": "ping"})
                continue
            await websocket.send_json(public_view(event))

    async def watch_client() -> None:
        # Nothing is expected from the client; this returns when it disconnects.
        with contextlib.suppress(WebSocketDisconnect):
            while True:
                await websocket.receive_text()

    tasks = [asyncio.create_task(send_events()), asyncio.create_task(watch_client())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        event_hub.unsubscribe(subscriber)
        with contextlib.suppress(RuntimeError):
            await websocket.close()
