from datetime import timedelta

import pytest
from httpx import AsyncClient
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core.cache import cache
from tests.conftest import API, TODAY, Baseline, Clock, auth, error_code, insert_booking, local

TOMORROW = TODAY + timedelta(days=1)


def names(r) -> list[str]:
    return [s["name"] for s in r.json()["items"]]


@pytest.fixture
async def redis_up(data: Baseline) -> None:
    try:
        await cache._redis.ping()  # type: ignore[union-attr]
    except Exception:
        pytest.skip("Redis not available")


# ---- browsing --------------------------------------------------------------------------------


async def test_list_shows_only_active_services(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/services")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 4
    assert "Old pipe service" not in names(r)
    item = body["items"][0]
    assert set(item) >= {"id", "name", "slug", "price", "duration_minutes", "category"}
    assert isinstance(item["price"], float)


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"q": "geyser"}, {"Geyser servicing"}),
        ({"q": "PLUMB"}, {"Kitchen sink repair", "Geyser servicing"}),  # category name match
        ({"q": "  "}, None),  # blank search is ignored
        ({"category": ["plumbing", "electrical"]}, {
            "Kitchen sink repair", "Geyser servicing", "Ceiling fan installation"
        }),
        ({"min_price": 1600, "max_price": 3000}, {"Kitchen sink repair", "Geyser servicing"}),
        ({"q": "nothing-matches"}, set()),
    ],
)  # fmt: skip
async def test_search_and_filters(
    client: AsyncClient, data: Baseline, params: dict, expected: set | None
) -> None:
    r = await client.get(f"{API}/services", params=params)
    assert r.status_code == 200
    if expected is None:
        assert r.json()["total"] == 4
    else:
        assert set(names(r)) == expected


async def test_min_price_above_max_price_is_rejected(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/services", params={"min_price": 5000, "max_price": 100})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "query.min_price"


async def test_sorting(client: AsyncClient, data: Baseline) -> None:
    by_price = await client.get(f"{API}/services", params={"sort": "price"})
    prices = [s["price"] for s in by_price.json()["items"]]
    assert prices == sorted(prices)

    by_price_desc = await client.get(f"{API}/services", params={"sort": "-price"})
    assert names(by_price_desc)[0] == "Room painting"

    by_name = await client.get(f"{API}/services", params={"sort": "name"})
    assert names(by_name) == sorted(names(by_name))

    bad = await client.get(f"{API}/services", params={"sort": "drop table"})
    assert bad.status_code == 422


async def test_recommended_sort_puts_popular_services_first(
    client: AsyncClient, data: Baseline
) -> None:
    await insert_booking(
        customer=data.aarati, service=data.fan, technician=data.electrician,
        area=data.baneshwor, start=local(TOMORROW, 10),
    )  # fmt: skip
    r = await client.get(f"{API}/services")
    assert names(r)[0] == "Ceiling fan installation"


async def test_pagination(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/services", params={"page_size": 3, "page": 2, "sort": "name"})
    body = r.json()
    assert (body["total"], body["pages"], body["page"], len(body["items"])) == (4, 2, 2, 1)
    beyond = await client.get(f"{API}/services", params={"page": 9})
    assert beyond.json()["items"] == []


async def test_categories_count_active_services(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/categories")
    assert r.status_code == 200
    counts = {c["slug"]: c["service_count"] for c in r.json()}
    assert counts == {"plumbing": 2, "electrical": 1, "painting": 1}
    assert [c["slug"] for c in r.json()] == ["plumbing", "electrical", "painting"]


async def test_areas(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/areas")
    assert [a["name"] for a in r.json()] == ["Baneshwor", "Thamel"]


# ---- detail and availability -----------------------------------------------------------------


async def test_detail_by_id_or_slug_with_next_available(
    client: AsyncClient, data: Baseline
) -> None:
    by_id = await client.get(f"{API}/services/{data.sink.id}")
    by_slug = await client.get(f"{API}/services/Kitchen-Sink-Repair")
    assert by_id.status_code == by_slug.status_code == 200
    body = by_id.json()
    assert body["id"] == by_slug.json()["id"]
    assert body["included"] == ["Inspection", "Repair"]
    # Frozen at 08:00 with 60 min notice: the 09:00 slot is the first one.
    assert body["next_available_at"] == "2026-12-01T09:00:00+05:45"


async def test_next_available_skips_full_slots(
    client: AsyncClient, data: Baseline, clock: Clock
) -> None:
    clock.set(local(TODAY, 15, 30))  # only 17:00 is left today for an hour-long job
    await insert_booking(
        customer=data.aarati, service=data.fan, technician=data.electrician,
        area=data.baneshwor, start=local(TODAY, 17),
    )  # fmt: skip
    r = await client.get(f"{API}/services/{data.fan.slug}")
    assert r.json()["next_available_at"] == "2026-12-02T09:00:00+05:45"


@pytest.mark.parametrize("ref", ["old-pipe-service", "9999", "no-such-thing"])
async def test_inactive_or_missing_service_is_404(
    client: AsyncClient, data: Baseline, ref: str
) -> None:
    r = await client.get(f"{API}/services/{ref}")
    assert r.status_code == 404
    assert error_code(r) == "not_found"


async def test_slots_reflect_technician_capacity(client: AsyncClient, data: Baseline) -> None:
    # Both plumbers busy 10:00-11:00 tomorrow.
    for tech, customer in zip(data.plumbers, (data.aarati, data.bikash), strict=True):
        await insert_booking(
            customer=customer, service=data.sink, technician=tech,
            area=data.baneshwor, start=local(TOMORROW, 10),
        )  # fmt: skip

    sink = await client.get(
        f"{API}/services/{data.sink.slug}/slots", params={"date": TOMORROW.isoformat()}
    )
    assert sink.status_code == 200
    body = sink.json()
    assert body["timezone"] == "Asia/Kathmandu"
    slots = {s["label"]: s for s in body["slots"]}
    assert list(slots) == [f"{h:02d}:00" for h in range(9, 18)]
    assert slots["10:00"] == {**slots["10:00"], "available": False, "reason": "full"}
    assert slots["09:00"]["available"] and slots["11:00"]["available"]
    assert slots["09:00"]["start"] == "2026-12-02T09:00:00+05:45"

    # A 90-minute job at 09:00 would run into the 10:00 bookings.
    geyser = await client.get(
        f"{API}/services/{data.geyser.slug}/slots", params={"date": TOMORROW.isoformat()}
    )
    gslots = {s["label"]: s for s in geyser.json()["slots"]}
    assert gslots["09:00"]["reason"] == "full"
    assert "17:00" not in gslots  # would end after 18:00

    # Electricians are unaffected by plumbing bookings.
    fan = await client.get(
        f"{API}/services/{data.fan.slug}/slots", params={"date": TOMORROW.isoformat()}
    )
    assert all(s["available"] for s in fan.json()["slots"])


async def test_cancelled_bookings_free_capacity(client: AsyncClient, data: Baseline) -> None:
    from app.models import BookingStatus

    await insert_booking(
        customer=data.aarati, service=data.fan, technician=data.electrician,
        area=data.baneshwor, start=local(TOMORROW, 10), status=BookingStatus.CANCELLED,
    )  # fmt: skip
    r = await client.get(
        f"{API}/services/{data.fan.slug}/slots", params={"date": TOMORROW.isoformat()}
    )
    assert all(s["available"] for s in r.json()["slots"])


async def test_slots_today_mark_past_times(
    client: AsyncClient, data: Baseline, clock: Clock
) -> None:
    clock.set(local(TODAY, 12, 30))
    r = await client.get(f"{API}/services/{data.sink.id}/slots", params={"date": TODAY.isoformat()})
    reasons = {s["label"]: s["reason"] for s in r.json()["slots"]}
    assert reasons["13:00"] == "past"  # within the 60-minute notice window
    assert reasons["14:00"] is None


@pytest.mark.parametrize("offset", [-1, 31])
async def test_slots_outside_booking_window(
    client: AsyncClient, data: Baseline, offset: int
) -> None:
    day = TODAY + timedelta(days=offset)
    r = await client.get(f"{API}/services/{data.sink.id}/slots", params={"date": day.isoformat()})
    assert r.status_code == 422
    assert error_code(r) == "invalid_date"


async def test_available_today_filter(client: AsyncClient, data: Baseline, clock: Clock) -> None:
    clock.set(local(TODAY, 15, 30))  # earliest start 16:30, so only a 17:00 hour-long slot fits
    r = await client.get(f"{API}/services", params={"available_today": "true"})
    assert set(names(r)) == {"Kitchen sink repair", "Ceiling fan installation"}
    assert r.headers["x-cache"] == "MISS"

    await insert_booking(
        customer=data.aarati, service=data.fan, technician=data.electrician,
        area=data.baneshwor, start=local(TODAY, 17),
    )  # fmt: skip
    r = await client.get(f"{API}/services", params={"available_today": "true"})
    assert set(names(r)) == {"Kitchen sink repair"}

    clock.set(local(TODAY, 17, 0))
    r = await client.get(f"{API}/services", params={"available_today": "true"})
    assert r.json()["total"] == 0


# ---- caching ---------------------------------------------------------------------------------


async def test_catalogue_is_cached_and_invalidated_on_admin_change(
    client: AsyncClient, data: Baseline, redis_up: None
) -> None:
    first = await client.get(f"{API}/services", params={"sort": "price"})
    second = await client.get(f"{API}/services", params={"sort": "price"})
    assert first.headers["x-cache"] == "MISS"
    assert second.headers["x-cache"] == "HIT"
    assert first.json() == second.json()

    other_params = await client.get(f"{API}/services", params={"sort": "name"})
    assert other_params.headers["x-cache"] == "MISS"

    detail = await client.get(f"{API}/services/{data.sink.id}")
    assert (await client.get(f"{API}/services/{data.sink.id}")).headers["x-cache"] == "HIT"
    assert detail.json()["price"] == 1800

    r = await client.patch(
        f"{API}/admin/services/{data.sink.id}", json={"price": 1999}, headers=auth(data.admin)
    )
    assert r.status_code == 200

    after = await client.get(f"{API}/services", params={"sort": "price"})
    assert after.headers["x-cache"] == "MISS"
    detail_after = await client.get(f"{API}/services/{data.sink.id}")
    assert detail_after.headers["x-cache"] == "MISS"
    assert detail_after.json()["price"] == 1999


async def test_cached_detail_still_has_live_availability(
    client: AsyncClient, data: Baseline, redis_up: None
) -> None:
    await client.get(f"{API}/services/{data.fan.id}")
    await insert_booking(
        customer=data.aarati, service=data.fan, technician=data.electrician,
        area=data.baneshwor, start=local(TODAY, 9),
    )  # fmt: skip
    r = await client.get(f"{API}/services/{data.fan.id}")
    assert r.headers["x-cache"] == "HIT"
    assert r.json()["next_available_at"] == "2026-12-01T10:00:00+05:45"


class BrokenRedis:
    """Stands in for an unreachable Redis: every call fails immediately."""

    def __init__(self) -> None:
        self.calls = 0

    async def _fail(self, *args, **kwargs):
        self.calls += 1
        raise RedisConnectionError("Connection refused")

    get = set = incr = _fail


async def test_api_keeps_working_when_redis_is_down(
    client: AsyncClient, data: Baseline, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = BrokenRedis()
    monkeypatch.setattr(cache, "_redis", broken)

    r = await client.get(f"{API}/services")
    assert r.status_code == 200
    assert r.headers["x-cache"] == "MISS"
    assert r.json()["total"] == 4
    assert broken.calls == 1

    # Within the cool-down Redis isn't tried again, so requests don't each wait on it.
    assert (await client.get(f"{API}/services/{data.sink.id}")).status_code == 200
    assert broken.calls == 1

    # Invalidation is still attempted so a recovered Redis never serves stale data.
    patch = await client.patch(
        f"{API}/admin/services/{data.sink.id}", json={"price": 1999}, headers=auth(data.admin)
    )
    assert patch.status_code == 200
    assert broken.calls == 2
