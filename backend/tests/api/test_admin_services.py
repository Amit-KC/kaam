import pytest
from httpx import AsyncClient

from tests.conftest import API, TODAY, Baseline, auth, error_code, insert_booking, local

URL = f"{API}/admin/services"


def new_service(data: Baseline, **overrides) -> dict:
    return {
        "name": "Water tank cleaning",
        "category_id": data.plumbing.id,
        "description": "Drain, scrub, and disinfect one rooftop tank.",
        "included": ["Draining", "Scrubbing"],
        "price": 2000,
        "duration_minutes": 120,
        **overrides,
    }


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", ""), ("POST", ""), ("GET", "/1"), ("PATCH", "/1"), ("DELETE", "/1")],
)
async def test_admin_service_routes_require_admin(
    client: AsyncClient, data: Baseline, method: str, path: str
) -> None:
    anon = await client.request(method, URL + path, json={})
    assert anon.status_code == 401
    customer = await client.request(method, URL + path, json={}, headers=auth(data.aarati))
    assert customer.status_code == 403


async def test_admin_list_includes_inactive_and_booking_counts(
    client: AsyncClient, data: Baseline
) -> None:
    await insert_booking(
        customer=data.aarati, service=data.sink, technician=data.plumbers[0],
        area=data.baneshwor, start=local(TODAY, 10),
    )  # fmt: skip
    headers = auth(data.admin)
    r = await client.get(URL, headers=headers)
    assert r.json()["total"] == 5
    by_name = {s["name"]: s for s in r.json()["items"]}
    assert by_name["Kitchen sink repair"]["booking_count"] == 1
    assert by_name["Old pipe service"]["is_active"] is False

    inactive = await client.get(URL, params={"is_active": "false"}, headers=headers)
    assert [s["name"] for s in inactive.json()["items"]] == ["Old pipe service"]

    popular = await client.get(URL, params={"sort": "-booking_count"}, headers=headers)
    assert popular.json()["items"][0]["name"] == "Kitchen sink repair"


async def test_create_service(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(URL, json=new_service(data), headers=auth(data.admin))
    assert r.status_code == 201
    body = r.json()
    assert body["slug"] == "water-tank-cleaning"
    assert body["booking_count"] == 0
    assert body["category"]["slug"] == "plumbing"

    public = await client.get(f"{API}/services/water-tank-cleaning")
    assert public.status_code == 200


async def test_duplicate_name_in_same_category_conflicts(
    client: AsyncClient, data: Baseline
) -> None:
    headers = auth(data.admin)
    r = await client.post(URL, json=new_service(data, name="kitchen SINK repair"), headers=headers)
    assert r.status_code == 409
    assert error_code(r) == "service_name_taken"

    # Same name in another category is allowed and gets a distinct slug.
    other = await client.post(
        URL,
        json=new_service(data, name="Kitchen sink repair", category_id=data.electrical.id),
        headers=headers,
    )
    assert other.status_code == 201
    assert other.json()["slug"] == "kitchen-sink-repair-2"


async def test_create_with_unknown_category(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(URL, json=new_service(data, category_id=999), headers=auth(data.admin))
    assert r.status_code == 422
    assert error_code(r) == "invalid_category"


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"price": 50}, "price"),
        ({"duration_minutes": 70}, "duration_minutes"),
        ({"name": "  "}, "name"),
        ({"included": ["x"] * 21}, "included"),
    ],
)
async def test_create_validation(
    client: AsyncClient, data: Baseline, overrides: dict, field: str
) -> None:
    r = await client.post(URL, json=new_service(data, **overrides), headers=auth(data.admin))
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == field


async def test_update_rename_changes_slug(client: AsyncClient, data: Baseline) -> None:
    r = await client.patch(
        f"{URL}/{data.sink.id}",
        json={"name": "Kitchen sink and drain repair", "price": 2100.5},
        headers=auth(data.admin),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["slug"] == "kitchen-sink-and-drain-repair"
    assert body["price"] == 2100.5
    assert body["duration_minutes"] == 60  # untouched


async def test_update_rejects_null_and_name_clash(client: AsyncClient, data: Baseline) -> None:
    headers = auth(data.admin)
    null = await client.patch(f"{URL}/{data.sink.id}", json={"price": None}, headers=headers)
    assert null.status_code == 422
    assert null.json()["error"]["details"][0]["field"] == "price"

    clash = await client.patch(
        f"{URL}/{data.sink.id}", json={"name": "Geyser servicing"}, headers=headers
    )
    assert clash.status_code == 409


async def test_deactivated_service_disappears_from_catalogue(
    client: AsyncClient, data: Baseline
) -> None:
    r = await client.patch(
        f"{URL}/{data.fan.id}", json={"is_active": False}, headers=auth(data.admin)
    )
    assert r.status_code == 200
    listing = await client.get(f"{API}/services")
    assert "Ceiling fan installation" not in [s["name"] for s in listing.json()["items"]]
    assert (await client.get(f"{API}/services/{data.fan.id}")).status_code == 404


async def test_delete_unused_service(client: AsyncClient, data: Baseline) -> None:
    headers = auth(data.admin)
    r = await client.delete(f"{URL}/{data.geyser.id}", headers=headers)
    assert r.status_code == 204
    assert (await client.get(f"{URL}/{data.geyser.id}", headers=headers)).status_code == 404
    assert (await client.delete(f"{URL}/{data.geyser.id}", headers=headers)).status_code == 404


async def test_delete_service_with_bookings_is_blocked(client: AsyncClient, data: Baseline) -> None:
    await insert_booking(
        customer=data.aarati, service=data.sink, technician=data.plumbers[0],
        area=data.baneshwor, start=local(TODAY, 10),
    )  # fmt: skip
    r = await client.delete(f"{URL}/{data.sink.id}", headers=auth(data.admin))
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "service_has_bookings"
    assert err["details"] == {"booking_count": 1}
