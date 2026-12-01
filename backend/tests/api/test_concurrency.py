"""Races that the database constraints and row locks must resolve correctly."""

import asyncio
from collections import Counter
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models import ACTIVE_BOOKING_STATUSES, Booking, BookingStatus
from app.services.availability_service import AvailabilityService
from tests.conftest import (
    API,
    TODAY,
    Baseline,
    auth,
    booking_payload,
    create_customer,
    error_code,
    insert_booking,
    iso,
    local,
)

TOMORROW = TODAY + timedelta(days=1)
URL = f"{API}/bookings"


async def _active_bookings(service_id: int) -> list[Booking]:
    async with SessionLocal() as s:
        rows = await s.scalars(
            select(Booking).where(
                Booking.service_id == service_id, Booking.status.in_(ACTIVE_BOOKING_STATUSES)
            )
        )
        return list(rows)


async def _customers(n: int, password_hash: str):
    return [await create_customer(f"racer{i}@example.com", password_hash) for i in range(n)]


async def test_parallel_requests_for_last_technician(
    client: AsyncClient, data: Baseline, password_hash: str
) -> None:
    """Five customers race for the only painter: exactly one wins."""
    racers = await _customers(5, password_hash)
    payload = booking_payload(data.painting_job, data.baneshwor, iso(TOMORROW, 9))

    responses = await asyncio.gather(
        *(client.post(URL, json=payload, headers=auth(c)) for c in racers)
    )

    assert Counter(r.status_code for r in responses) == {201: 1, 409: 4}
    assert {error_code(r) for r in responses if r.status_code == 409} == {"slot_unavailable"}
    assert len(await _active_bookings(data.painting_job.id)) == 1


async def test_parallel_requests_fill_each_technician_once(
    client: AsyncClient, data: Baseline, password_hash: str
) -> None:
    """Four customers race for two plumbers: two win, each with a different plumber."""
    racers = await _customers(4, password_hash)
    payload = booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10))

    responses = await asyncio.gather(
        *(client.post(URL, json=payload, headers=auth(c)) for c in racers)
    )

    winners = [r.json() for r in responses if r.status_code == 201]
    assert len(winners) == 2
    assert {w["technician"]["id"] for w in winners} == {t.id for t in data.plumbers}
    assert all(r.status_code in (201, 409) for r in responses)


async def test_double_submit_creates_one_booking(client: AsyncClient, data: Baseline) -> None:
    payload = booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10))
    headers = auth(data.aarati)

    responses = await asyncio.gather(client.post(URL, json=payload, headers=headers),
                                     client.post(URL, json=payload, headers=headers))  # fmt: skip

    assert sorted(r.status_code for r in responses) == [201, 409]
    loser = next(r for r in responses if r.status_code == 409)
    assert error_code(loser) == "customer_overlap"
    assert len(await _active_bookings(data.sink.id)) == 1


async def test_falls_through_to_next_technician_when_first_was_just_taken(
    client: AsyncClient, data: Baseline, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Availability read says Ram is free, but a concurrent booking took him before our insert.

    The exclusion constraint rejects the insert inside a savepoint and the service retries with
    the next candidate in the same transaction.
    """
    ram, hari = data.plumbers
    await insert_booking(
        customer=data.bikash, service=data.sink, technician=ram,
        area=data.baneshwor, start=local(TOMORROW, 10),
    )  # fmt: skip

    async def stale_candidates(self, service, start):
        return [ram.id, hari.id]

    monkeypatch.setattr(AvailabilityService, "free_technicians", stale_candidates)

    r = await client.post(
        URL, json=booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)),
        headers=auth(data.aarati),
    )  # fmt: skip
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["technician"]["id"] == hari.id
    assert len(body["status_history"]) == 1  # savepoint rollback left the transaction usable

    async with SessionLocal() as s:
        total = await s.scalar(select(func.count()).select_from(Booking))
    assert total == 2


async def test_all_candidates_taken_concurrently(
    client: AsyncClient, data: Baseline, monkeypatch: pytest.MonkeyPatch
) -> None:
    await insert_booking(
        customer=data.bikash, service=data.fan, technician=data.electrician,
        area=data.baneshwor, start=local(TOMORROW, 10),
    )  # fmt: skip

    async def stale_candidates(self, service, start):
        return [data.electrician.id]

    monkeypatch.setattr(AvailabilityService, "free_technicians", stale_candidates)

    r = await client.post(
        URL, json=booking_payload(data.fan, data.baneshwor, iso(TOMORROW, 10)),
        headers=auth(data.aarati),
    )  # fmt: skip
    assert r.status_code == 409
    assert error_code(r) == "slot_unavailable"


async def test_concurrent_admin_status_changes(client: AsyncClient, data: Baseline) -> None:
    """Two admins act on the same pending booking: the row lock serialises them and the
    optimistic check turns the second into a 409 instead of a silent overwrite."""
    b = await insert_booking(
        customer=data.aarati, service=data.sink, technician=data.plumbers[0],
        area=data.baneshwor, start=local(TOMORROW, 10),
    )  # fmt: skip
    headers = auth(data.admin)
    url = f"{API}/admin/bookings/{b.id}/status"

    confirm, cancel = await asyncio.gather(
        client.patch(url, json={"status": "CONFIRMED", "expected_status": "PENDING"},
                     headers=headers),
        client.patch(url, json={"status": "CANCELLED", "expected_status": "PENDING"},
                     headers=headers),
    )  # fmt: skip

    assert sorted([confirm.status_code, cancel.status_code]) == [200, 409]
    loser = confirm if confirm.status_code == 409 else cancel
    assert error_code(loser) == "booking_modified"

    detail = await client.get(f"{API}/admin/bookings/{b.id}", headers=headers)
    assert len(detail.json()["status_history"]) == 2
    winner = confirm if confirm.status_code == 200 else cancel
    assert detail.json()["status"] == winner.json()["status"]
    assert detail.json()["status"] in (BookingStatus.CONFIRMED, BookingStatus.CANCELLED)
