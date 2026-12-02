"""WebSocket live booking updates, run in-process over httpx-ws's ASGI transport."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

import pytest
from httpx import AsyncClient
from httpx_ws import WebSocketDisconnect, WebSocketUpgradeError, aconnect_ws
from httpx_ws.transport import ASGIWebSocketTransport

from app.core.events import event_hub
from app.core.security import create_access_token, create_ws_ticket
from app.main import app
from tests.conftest import (
    API,
    TODAY,
    Baseline,
    auth,
    booking_payload,
    insert_booking,
    iso,
    local,
)

TOMORROW = TODAY + timedelta(days=1)
WS = f"{API}/ws/bookings"


@asynccontextmanager
async def ws_session() -> AsyncIterator[AsyncClient]:
    # Opened inside each test: the transport's task group must enter and exit in the same task,
    # which an async pytest fixture doesn't guarantee.
    async with AsyncClient(transport=ASGIWebSocketTransport(app), base_url="http://test") as c:
        yield c


def ticket_for(user) -> str:
    return create_ws_ticket(user.id)[0]


async def next_event(ws, wait: float = 3.0) -> dict:
    """Next non-ping message."""
    while True:
        message = await ws.receive_json(timeout=wait)
        if message.get("type") != "ping":
            return message


async def test_ticket_endpoint_requires_sign_in(client: AsyncClient, data: Baseline) -> None:
    assert (await client.post(f"{API}/auth/ws-ticket")).status_code == 401
    r = await client.post(f"{API}/auth/ws-ticket", headers=auth(data.aarati))
    assert r.status_code == 200
    assert r.json()["expires_in"] == 60


@pytest.mark.parametrize("ticket", [None, "garbage", "access-token"])
async def test_connection_needs_a_valid_ticket(data: Baseline, ticket: str | None) -> None:
    if ticket == "access-token":
        # An access token isn't a ticket, even though it's signed with the same key.
        ticket = create_access_token(data.aarati.id, "CUSTOMER")[0]
    url = WS if ticket is None else f"{WS}?ticket={ticket}"
    # Refused before accept: an HTTP 403 on a real server, a 1008 close in-process.
    async with ws_session() as ws_client:
        with pytest.raises((WebSocketUpgradeError, WebSocketDisconnect)):
            async with aconnect_ws(url, ws_client):
                pass


async def test_customer_sees_status_change_of_own_booking(data: Baseline) -> None:
    async with ws_session() as ws_client:
        b = await insert_booking(
            customer=data.aarati, service=data.sink, technician=data.plumbers[0],
            area=data.baneshwor, start=local(TOMORROW, 10),
        )  # fmt: skip
        async with aconnect_ws(f"{WS}?ticket={ticket_for(data.aarati)}", ws_client) as ws:
            r = await ws_client.patch(
                f"{API}/admin/bookings/{b.id}/status",
                json={"status": "CONFIRMED"},
                headers=auth(data.admin),
            )
            assert r.status_code == 200
            event = await next_event(ws)

        assert event == {
            "type": "booking.updated",
            "kind": "status_changed",
            "booking_id": b.id,
            "reference": f"BK-{b.id:04d}",
            "status": "CONFIRMED",
            "service": "Kitchen sink repair",
        }


async def test_customer_never_sees_other_customers_bookings(data: Baseline) -> None:
    async with ws_session() as ws_client:
        theirs = await insert_booking(
            customer=data.bikash, service=data.sink, technician=data.plumbers[0],
            area=data.baneshwor, start=local(TOMORROW, 10),
        )  # fmt: skip
        mine = await insert_booking(
            customer=data.aarati, service=data.fan, technician=data.electrician,
            area=data.baneshwor, start=local(TOMORROW, 12),
        )  # fmt: skip
        async with aconnect_ws(f"{WS}?ticket={ticket_for(data.aarati)}", ws_client) as ws:
            for booking in (theirs, mine):
                await ws_client.patch(
                    f"{API}/admin/bookings/{booking.id}/status",
                    json={"status": "CANCELLED"},
                    headers=auth(data.admin),
                )
            event = await next_event(ws)

        # Bikash's change came first but was never delivered to Aarati.
        assert event["booking_id"] == mine.id
        assert event["kind"] == "cancelled"


async def test_admin_sees_new_bookings_and_customer_cancellations(data: Baseline) -> None:
    async with ws_session() as ws_client:
        async with aconnect_ws(f"{WS}?ticket={ticket_for(data.admin)}", ws_client) as ws:
            created = await ws_client.post(
                f"{API}/bookings",
                json=booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)),
                headers=auth(data.aarati),
            )
            assert created.status_code == 201
            first = await next_event(ws)

            booking_id = created.json()["id"]
            await ws_client.post(f"{API}/bookings/{booking_id}/cancel", headers=auth(data.aarati))
            second = await next_event(ws)

        assert (first["kind"], first["status"], first["booking_id"]) == (
            "created",
            "PENDING",
            booking_id,
        )
        assert (second["kind"], second["status"]) == ("cancelled", "CANCELLED")


async def test_disconnect_unsubscribes(data: Baseline) -> None:
    before = event_hub.subscriber_count
    async with (
        ws_session() as ws_client,
        aconnect_ws(f"{WS}?ticket={ticket_for(data.aarati)}", ws_client),
    ):
        await asyncio.sleep(0.1)
        assert event_hub.subscriber_count == before + 1
    for _ in range(20):
        if event_hub.subscriber_count == before:
            break
        await asyncio.sleep(0.05)
    assert event_hub.subscriber_count == before
