from datetime import timedelta

import pytest
from httpx import AsyncClient

from app.models import Booking, BookingStatus
from tests.conftest import (
    API,
    TODAY,
    Baseline,
    Clock,
    auth,
    booking_payload,
    error_code,
    insert_booking,
    iso,
    local,
)

TOMORROW = TODAY + timedelta(days=1)
URL = f"{API}/admin/bookings"


@pytest.fixture
def notifications(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    sent: list[dict] = []

    async def record(**kwargs) -> None:
        sent.append(kwargs)

    monkeypatch.setattr("app.api.v1.bookings.notify_customer", record)
    return sent


async def _book(data: Baseline, service, tech, start, status=BookingStatus.PENDING, customer=None):
    return await insert_booking(
        customer=customer or data.aarati, service=service, technician=tech,
        area=data.baneshwor, start=start, status=status,
    )  # fmt: skip


async def _patch(client: AsyncClient, data: Baseline, booking_id: int, **body):
    return await client.patch(f"{URL}/{booking_id}/status", json=body, headers=auth(data.admin))


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", ""), ("GET", "/status-counts"), ("GET", "/1"), ("PATCH", "/1/status")],
)
async def test_admin_booking_routes_require_admin(
    client: AsyncClient, data: Baseline, method: str, path: str
) -> None:
    body = {"status": "CONFIRMED"}
    assert (await client.request(method, URL + path, json=body)).status_code == 401
    r = await client.request(method, URL + path, json=body, headers=auth(data.aarati))
    assert r.status_code == 403


# ---- list and counts -------------------------------------------------------------------------


@pytest.fixture
async def bookings(data: Baseline) -> dict[str, Booking]:
    return {
        "a_pending": await _book(data, data.sink, data.plumbers[0], local(TOMORROW, 10)),
        "a_confirmed": await _book(data, data.fan, data.electrician, local(TOMORROW, 14),
                                   BookingStatus.CONFIRMED),
        "b_completed": await _book(data, data.geyser, data.plumbers[1],
                                   local(TODAY - timedelta(days=2), 9), BookingStatus.COMPLETED,
                                   customer=data.bikash),
        "b_cancelled": await _book(data, data.painting_job, data.painter,
                                   local(TODAY + timedelta(days=3), 9), BookingStatus.CANCELLED,
                                   customer=data.bikash),
    }  # fmt: skip


async def _ids(client: AsyncClient, data: Baseline, **params) -> list[int]:
    r = await client.get(URL, params=params, headers=auth(data.admin))
    assert r.status_code == 200, r.text
    return [b["id"] for b in r.json()["items"]]


async def test_list_all_bookings_with_customer(
    client: AsyncClient, data: Baseline, bookings: dict
) -> None:
    r = await client.get(URL, headers=auth(data.admin))
    body = r.json()
    assert body["total"] == 4
    assert {b["customer"]["email"] for b in body["items"]} == {
        "aarati@example.com", "bikash@example.com",
    }  # fmt: skip
    # Default sort: latest scheduled first.
    starts = [b["scheduled_start"] for b in body["items"]]
    assert starts == sorted(starts, reverse=True)


async def test_admin_filters(client: AsyncClient, data: Baseline, bookings: dict) -> None:
    b = {k: v.id for k, v in bookings.items()}

    statuses = await _ids(client, data, status=["PENDING", "CONFIRMED"], sort="id")
    assert statuses == [b["a_pending"], b["a_confirmed"]]
    assert await _ids(client, data, customer_id=data.bikash.id, sort="id") == [
        b["b_completed"], b["b_cancelled"],
    ]  # fmt: skip
    assert await _ids(client, data, service_id=data.fan.id) == [b["a_confirmed"]]
    assert await _ids(client, data, technician_id=data.painter.id) == [b["b_cancelled"]]
    assert set(
        await _ids(client, data, date_from=TOMORROW.isoformat(), date_to=TOMORROW.isoformat())
    ) == {b["a_pending"], b["a_confirmed"]}
    assert await _ids(client, data, date_to=TODAY.isoformat()) == [b["b_completed"]]


@pytest.mark.parametrize("term", ["BK-0003", "bk3", "3", "0003"])
async def test_search_by_reference(
    client: AsyncClient, data: Baseline, bookings: dict, term: str
) -> None:
    assert await _ids(client, data, q=term) == [bookings["b_completed"].id]


async def test_search_by_customer_or_service(
    client: AsyncClient, data: Baseline, bookings: dict
) -> None:
    assert len(await _ids(client, data, q="aarati")) == 2
    assert len(await _ids(client, data, q="bikash@")) == 2
    assert await _ids(client, data, q="ceiling") == [bookings["a_confirmed"].id]


async def test_invalid_date_range(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(
        URL, params={"date_from": "2026-12-10", "date_to": "2026-12-01"}, headers=auth(data.admin)
    )
    assert r.status_code == 422


async def test_status_counts_ignore_status_filter(
    client: AsyncClient, data: Baseline, bookings: dict
) -> None:
    headers = auth(data.admin)
    r = await client.get(f"{URL}/status-counts", params={"status": "PENDING"}, headers=headers)
    assert r.json() == {
        "PENDING": 1, "CONFIRMED": 1, "IN_PROGRESS": 0, "COMPLETED": 1, "CANCELLED": 1, "total": 4,
    }  # fmt: skip
    scoped = await client.get(
        f"{URL}/status-counts", params={"customer_id": data.bikash.id}, headers=headers
    )
    assert scoped.json()["total"] == 2


async def test_admin_detail_shows_admin_permissions(
    client: AsyncClient, data: Baseline, bookings: dict
) -> None:
    r = await client.get(f"{URL}/{bookings['a_confirmed'].id}", headers=auth(data.admin))
    assert r.json()["permissions"]["allowed_transitions"] == ["IN_PROGRESS", "CANCELLED"]
    assert (await client.get(f"{URL}/9999", headers=auth(data.admin))).status_code == 404


# ---- status workflow -------------------------------------------------------------------------


async def test_full_lifecycle_on_the_day(
    client: AsyncClient, data: Baseline, clock: Clock, notifications: list
) -> None:
    created = await client.post(
        f"{API}/bookings", json=booking_payload(data.sink, data.baneshwor, iso(TODAY, 10)),
        headers=auth(data.aarati),
    )  # fmt: skip
    booking_id = created.json()["id"]

    clock.set(local(TODAY, 9, 15))
    confirmed = await _patch(client, data, booking_id, status="CONFIRMED",
                             expected_status="PENDING", note="Called customer")  # fmt: skip
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status_changed_at"] == "2026-12-01T09:15:00+05:45"

    clock.set(local(TODAY, 10, 5))
    started = await _patch(client, data, booking_id, status="IN_PROGRESS",
                           expected_status="CONFIRMED")  # fmt: skip
    assert started.status_code == 200
    assert started.json()["permissions"]["allowed_transitions"] == ["COMPLETED"]

    clock.set(local(TODAY, 11, 0))
    done = await _patch(client, data, booking_id, status="COMPLETED")
    assert done.status_code == 200
    body = done.json()
    assert body["permissions"] == {
        "allowed_transitions": [], "can_cancel": False,
        "cancel_blocked_reason": "This booking can no longer be cancelled.",
    }  # fmt: skip
    history = [(h["from_status"], h["to_status"]) for h in body["status_history"]]
    assert history == [
        (None, "PENDING"), ("PENDING", "CONFIRMED"),
        ("CONFIRMED", "IN_PROGRESS"), ("IN_PROGRESS", "COMPLETED"),
    ]  # fmt: skip
    assert body["status_history"][1]["note"] == "Called customer"
    assert body["status_history"][1]["changed_by"]["role"] == "ADMIN"
    assert [n["event"] for n in notifications] == ["created", "CONFIRMED", "IN_PROGRESS",
                                                   "COMPLETED"]  # fmt: skip

    # The customer sees the finished job under "past" and can't cancel it.
    mine = await client.get(f"{API}/bookings/{booking_id}", headers=auth(data.aarati))
    permissions = mine.json()["permissions"]
    assert permissions["can_cancel"] is False
    assert permissions["cancel_blocked_reason"] == "Completed jobs can't be cancelled."


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (BookingStatus.PENDING, "IN_PROGRESS"),
        (BookingStatus.PENDING, "COMPLETED"),
        (BookingStatus.CONFIRMED, "PENDING"),
        (BookingStatus.IN_PROGRESS, "CANCELLED"),
        (BookingStatus.COMPLETED, "CANCELLED"),
        (BookingStatus.CANCELLED, "CONFIRMED"),
        (BookingStatus.CONFIRMED, "CONFIRMED"),
    ],
)
async def test_invalid_transitions_are_rejected(
    client: AsyncClient, data: Baseline, current: BookingStatus, target: str
) -> None:
    b = await _book(data, data.sink, data.plumbers[0], local(TODAY, 9), current)
    r = await _patch(client, data, b.id, status=target)
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "invalid_transition"
    assert err["details"]["from"] == current.value
    assert err["details"]["to"] == target

    unchanged = await client.get(f"{URL}/{b.id}", headers=auth(data.admin))
    assert unchanged.json()["status"] == current.value
    assert len(unchanged.json()["status_history"]) == 1


async def test_unknown_status_value(client: AsyncClient, data: Baseline) -> None:
    b = await _book(data, data.sink, data.plumbers[0], local(TOMORROW, 9))
    r = await _patch(client, data, b.id, status="DONE")
    assert r.status_code == 422
    assert error_code(r) == "validation_error"


async def test_stale_expected_status_conflicts(client: AsyncClient, data: Baseline) -> None:
    b = await _book(data, data.sink, data.plumbers[0], local(TOMORROW, 9), BookingStatus.CONFIRMED)
    r = await _patch(client, data, b.id, status="CANCELLED", expected_status="PENDING")
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "booking_modified"
    assert err["details"] == {"current_status": "CONFIRMED"}


async def test_cannot_start_before_scheduled_day(
    client: AsyncClient, data: Baseline, clock: Clock
) -> None:
    b = await _book(data, data.sink, data.plumbers[0], local(TOMORROW, 9), BookingStatus.CONFIRMED)
    early = await _patch(client, data, b.id, status="IN_PROGRESS")
    assert early.status_code == 422
    assert error_code(early) == "too_early"

    clock.set(local(TOMORROW, 8, 50))
    assert (await _patch(client, data, b.id, status="IN_PROGRESS")).status_code == 200


async def test_admin_cancel_frees_slot(client: AsyncClient, data: Baseline) -> None:
    b = await _book(data, data.fan, data.electrician, local(TOMORROW, 10), BookingStatus.CONFIRMED)
    r = await _patch(client, data, b.id, status="CANCELLED", note="Technician sick")
    assert r.status_code == 200
    slots = await client.get(
        f"{API}/services/{data.fan.id}/slots", params={"date": TOMORROW.isoformat()}
    )
    assert next(s for s in slots.json()["slots"] if s["label"] == "10:00")["available"]


async def test_update_missing_booking(client: AsyncClient, data: Baseline) -> None:
    r = await _patch(client, data, 9999, status="CONFIRMED")
    assert r.status_code == 404
