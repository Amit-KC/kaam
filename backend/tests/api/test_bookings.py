from datetime import UTC, timedelta

import pytest
from httpx import AsyncClient

from app.models import BookingStatus
from tests.conftest import (
    API,
    TODAY,
    Baseline,
    auth,
    booking_payload,
    error_code,
    insert_booking,
    iso,
    local,
)

TOMORROW = TODAY + timedelta(days=1)
URL = f"{API}/bookings"


@pytest.fixture
def notifications(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    sent: list[dict] = []

    async def record(**kwargs) -> None:
        sent.append(kwargs)

    monkeypatch.setattr("app.api.v1.bookings.notify_customer", record)
    return sent


# ---- create ----------------------------------------------------------------------------------


async def test_create_booking(client: AsyncClient, data: Baseline, notifications: list) -> None:
    r = await client.post(
        URL,
        json=booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10), notes="  Gate 4  "),
        headers=auth(data.aarati),
    )
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["reference"] == "BK-0001"
    assert b["status"] == "PENDING"
    assert b["price"] == 1800.0
    assert b["notes"] == "Gate 4"
    assert b["scheduled_start"] == "2026-12-02T10:00:00+05:45"
    assert b["scheduled_end"] == "2026-12-02T11:00:00+05:45"
    assert b["service"]["category"]["slug"] == "plumbing"
    assert b["technician"]["id"] in {t.id for t in data.plumbers}
    assert b["customer"]["email"] == "aarati@example.com"
    assert b["permissions"] == {
        "allowed_transitions": ["CANCELLED"],
        "can_cancel": True,
        "cancel_blocked_reason": None,
    }
    [history] = b["status_history"]
    assert history["from_status"] is None
    assert history["to_status"] == "PENDING"
    assert history["changed_by"]["full_name"] == "Aarati Shrestha"

    assert notifications == [
        {"email": "aarati@example.com", "ref": "BK-0001", "when": "Wed 2 Dec, 10:00",
         "event": "created"}
    ]  # fmt: skip


async def test_accepts_equivalent_utc_time(client: AsyncClient, data: Baseline) -> None:
    utc_start = local(TOMORROW, 10).astimezone(UTC).isoformat()
    assert utc_start == "2026-12-02T04:15:00+00:00"
    r = await client.post(
        URL, json=booking_payload(data.sink, data.baneshwor, utc_start), headers=auth(data.aarati)
    )
    assert r.status_code == 201
    assert r.json()["scheduled_start"] == "2026-12-02T10:00:00+05:45"


async def test_assigns_least_busy_technician(client: AsyncClient, data: Baseline) -> None:
    ram, hari = data.plumbers
    await insert_booking(
        customer=data.bikash, service=data.sink, technician=ram,
        area=data.baneshwor, start=local(TOMORROW, 14),
    )  # fmt: skip
    r = await client.post(
        URL, json=booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)),
        headers=auth(data.aarati),
    )  # fmt: skip
    assert r.json()["technician"]["id"] == hari.id


async def test_price_is_a_snapshot(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(
        URL, json=booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)),
        headers=auth(data.aarati),
    )  # fmt: skip
    booking_id = r.json()["id"]
    await client.patch(
        f"{API}/admin/services/{data.sink.id}", json={"price": 5000}, headers=auth(data.admin)
    )
    detail = await client.get(f"{URL}/{booking_id}", headers=auth(data.aarati))
    assert detail.json()["price"] == 1800.0


async def test_full_slot_is_rejected(client: AsyncClient, data: Baseline) -> None:
    await insert_booking(
        customer=data.bikash, service=data.fan, technician=data.electrician,
        area=data.baneshwor, start=local(TOMORROW, 10),
    )  # fmt: skip
    r = await client.post(
        URL, json=booking_payload(data.fan, data.baneshwor, iso(TOMORROW, 10, 0)),
        headers=auth(data.aarati),
    )  # fmt: skip
    assert r.status_code == 409
    assert error_code(r) == "slot_unavailable"
    assert "10:00" in r.json()["error"]["message"]


async def test_partial_overlap_with_long_job_is_rejected(
    client: AsyncClient, data: Baseline
) -> None:
    # The painter is busy 09:00-13:00; a 4-hour job at 12:00 would overlap.
    await insert_booking(
        customer=data.bikash, service=data.painting_job, technician=data.painter,
        area=data.baneshwor, start=local(TOMORROW, 9),
    )  # fmt: skip
    headers = auth(data.aarati)
    clash = await client.post(
        URL, json=booking_payload(data.painting_job, data.thamel, iso(TOMORROW, 12)),
        headers=headers,
    )  # fmt: skip
    assert clash.status_code == 409
    ok = await client.post(
        URL, json=booking_payload(data.painting_job, data.thamel, iso(TOMORROW, 13)),
        headers=headers,
    )  # fmt: skip
    assert ok.status_code == 201


async def test_customer_cannot_double_book_themselves(client: AsyncClient, data: Baseline) -> None:
    headers = auth(data.aarati)
    first = await client.post(
        URL, json=booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)), headers=headers
    )
    assert first.status_code == 201
    # Different service and technician, same time: still a clash for the customer.
    clash = await client.post(
        URL, json=booking_payload(data.fan, data.baneshwor, iso(TOMORROW, 10)), headers=headers
    )
    assert clash.status_code == 409
    assert error_code(clash) == "customer_overlap"
    # Back-to-back is fine.
    after = await client.post(
        URL, json=booking_payload(data.fan, data.baneshwor, iso(TOMORROW, 11)), headers=headers
    )
    assert after.status_code == 201


@pytest.mark.parametrize(
    ("start", "code"),
    [
        (iso(TOMORROW, 10, 30), "invalid_slot"),
        (iso(TOMORROW, 18), "invalid_slot"),
        (iso(TODAY - timedelta(days=1), 10), "invalid_slot"),
        (iso(TODAY, 8), "invalid_slot"),
        (iso(TODAY + timedelta(days=31), 10), "invalid_slot"),
        ("2026-12-02T10:00:00", "validation_error"),  # no timezone
        ("tomorrow at ten", "validation_error"),
    ],
)
async def test_invalid_start_times(
    client: AsyncClient, data: Baseline, start: str, code: str
) -> None:
    r = await client.post(
        URL, json=booking_payload(data.sink, data.baneshwor, start), headers=auth(data.aarati)
    )
    assert r.status_code == 422
    assert error_code(r) == code
    assert r.json()["error"]["details"][0]["field"] == "scheduled_start"


async def test_inactive_or_unknown_service(client: AsyncClient, data: Baseline) -> None:
    headers = auth(data.aarati)
    for service_id in (data.retired.id, 999):
        payload = {**booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)),
                   "service_id": service_id}  # fmt: skip
        r = await client.post(URL, json=payload, headers=headers)
        assert r.status_code == 422
        assert error_code(r) == "service_unavailable"


async def test_unknown_area(client: AsyncClient, data: Baseline) -> None:
    payload = {**booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)), "area_id": 999}
    r = await client.post(URL, json=payload, headers=auth(data.aarati))
    assert r.status_code == 422
    assert error_code(r) == "invalid_area"


async def test_address_is_required(client: AsyncClient, data: Baseline) -> None:
    payload = booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10), address_line="  ab ")
    r = await client.post(URL, json=payload, headers=auth(data.aarati))
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "address_line"


async def test_admins_cannot_book(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(
        URL, json=booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)),
        headers=auth(data.admin),
    )  # fmt: skip
    assert r.status_code == 403
    assert error_code(r) == "admins_cannot_book"


async def test_booking_requires_login(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(URL, json=booking_payload(data.sink, data.baneshwor, iso(TOMORROW, 10)))
    assert r.status_code == 401


# ---- list, summary, detail -------------------------------------------------------------------


async def _arrange_history(data: Baseline) -> dict[str, int]:
    def put(service, tech, start, status, customer=None):
        return insert_booking(
            customer=customer or data.aarati, service=service, technician=tech,
            area=data.baneshwor, start=start, status=status,
        )  # fmt: skip

    later = await put(data.sink, data.plumbers[0], local(TODAY + timedelta(days=5), 10),
                      BookingStatus.PENDING)  # fmt: skip
    soon = await put(data.fan, data.electrician, local(TOMORROW, 9), BookingStatus.CONFIRMED)
    done = await put(data.sink, data.plumbers[1], local(TODAY - timedelta(days=3), 11),
                     BookingStatus.COMPLETED)  # fmt: skip
    cancelled = await put(data.geyser, data.plumbers[0], local(TODAY - timedelta(days=2), 9),
                          BookingStatus.CANCELLED)  # fmt: skip
    others = await put(data.fan, data.electrician, local(TOMORROW, 14), BookingStatus.PENDING,
                       customer=data.bikash)  # fmt: skip
    return {"later": later.id, "soon": soon.id, "done": done.id, "cancelled": cancelled.id,
            "others": others.id}  # fmt: skip


async def test_list_scopes(client: AsyncClient, data: Baseline) -> None:
    ids = await _arrange_history(data)
    headers = auth(data.aarati)

    async def scope(name: str) -> list[int]:
        r = await client.get(URL, params={"scope": name}, headers=headers)
        assert r.status_code == 200
        return [b["id"] for b in r.json()["items"]]

    assert await scope("upcoming") == [ids["soon"], ids["later"]]  # soonest first
    assert await scope("past") == [ids["done"]]
    assert await scope("cancelled") == [ids["cancelled"]]
    assert set(await scope("all")) == {ids["later"], ids["soon"], ids["done"], ids["cancelled"]}
    assert (await client.get(URL, params={"scope": "bogus"}, headers=headers)).status_code == 422


async def test_summary(client: AsyncClient, data: Baseline) -> None:
    ids = await _arrange_history(data)
    r = await client.get(f"{URL}/summary", headers=auth(data.aarati))
    body = r.json()
    assert (body["upcoming"], body["past"], body["cancelled"]) == (2, 1, 1)
    assert body["next_booking"]["id"] == ids["soon"]

    empty = await client.get(f"{URL}/summary", headers=auth(data.admin))
    assert empty.json() == {"upcoming": 0, "past": 0, "cancelled": 0, "next_booking": None}


async def test_customers_only_see_their_own_bookings(client: AsyncClient, data: Baseline) -> None:
    ids = await _arrange_history(data)
    own = await client.get(f"{URL}/{ids['soon']}", headers=auth(data.aarati))
    assert own.status_code == 200

    # Someone else's booking is indistinguishable from a missing one.
    other = await client.get(f"{URL}/{ids['others']}", headers=auth(data.aarati))
    missing = await client.get(f"{URL}/99999", headers=auth(data.aarati))
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json()


# ---- cancel ----------------------------------------------------------------------------------


async def test_cancel_frees_the_slot(
    client: AsyncClient, data: Baseline, notifications: list
) -> None:
    headers = auth(data.aarati)
    created = await client.post(
        URL, json=booking_payload(data.fan, data.baneshwor, iso(TOMORROW, 10)), headers=headers
    )
    booking_id = created.json()["id"]

    r = await client.post(f"{URL}/{booking_id}/cancel", json={"reason": "Fixed it myself"},
                          headers=headers)  # fmt: skip
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "CANCELLED"
    assert body["permissions"]["can_cancel"] is False
    assert body["permissions"]["cancel_blocked_reason"] == "This booking is already cancelled."
    last = body["status_history"][-1]
    assert (last["from_status"], last["to_status"], last["note"]) == (
        "PENDING", "CANCELLED", "Fixed it myself",
    )  # fmt: skip
    assert notifications[-1]["event"] == "CANCELLED"

    # The only electrician is free again, so someone else can take 10:00.
    rebook = await client.post(
        URL, json=booking_payload(data.fan, data.thamel, iso(TOMORROW, 10)),
        headers=auth(data.bikash),
    )  # fmt: skip
    assert rebook.status_code == 201


async def test_cancel_without_body(client: AsyncClient, data: Baseline) -> None:
    b = await insert_booking(
        customer=data.aarati, service=data.sink, technician=data.plumbers[0],
        area=data.baneshwor, start=local(TOMORROW, 10), status=BookingStatus.CONFIRMED,
    )  # fmt: skip
    r = await client.post(f"{URL}/{b.id}/cancel", headers=auth(data.aarati))
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELLED"


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (BookingStatus.IN_PROGRESS, "in progress"),
        (BookingStatus.COMPLETED, "Completed"),
        (BookingStatus.CANCELLED, "already cancelled"),
    ],
)
async def test_cannot_cancel_after_work_starts(
    client: AsyncClient, data: Baseline, status: BookingStatus, message: str
) -> None:
    b = await insert_booking(
        customer=data.aarati, service=data.sink, technician=data.plumbers[0],
        area=data.baneshwor, start=local(TODAY, 9), status=status,
    )  # fmt: skip
    r = await client.post(f"{URL}/{b.id}/cancel", headers=auth(data.aarati))
    assert r.status_code == 422
    assert error_code(r) == "not_cancellable"
    assert message in r.json()["error"]["message"]


async def test_cannot_cancel_someone_elses_booking(client: AsyncClient, data: Baseline) -> None:
    b = await insert_booking(
        customer=data.bikash, service=data.sink, technician=data.plumbers[0],
        area=data.baneshwor, start=local(TOMORROW, 10),
    )  # fmt: skip
    r = await client.post(f"{URL}/{b.id}/cancel", headers=auth(data.aarati))
    assert r.status_code == 404
    still = await client.get(f"{URL}/{b.id}", headers=auth(data.bikash))
    assert still.json()["status"] == "PENDING"
