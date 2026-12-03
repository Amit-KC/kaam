from httpx import AsyncClient

from app.models import BookingStatus
from tests.conftest import API, TODAY, Baseline, auth, error_code, insert_booking, local


async def test_users_list_is_admin_only(client: AsyncClient, data: Baseline) -> None:
    assert (await client.get(f"{API}/users")).status_code == 401
    customer = await client.get(f"{API}/users", headers=auth(data.aarati))
    assert customer.status_code == 403
    assert error_code(customer) == "forbidden"


async def test_users_list_with_booking_counts_filters_and_sort(
    client: AsyncClient, data: Baseline
) -> None:
    await insert_booking(
        customer=data.aarati,
        service=data.sink,
        technician=data.plumbers[0],
        area=data.baneshwor,
        start=local(TODAY, 10),
        status=BookingStatus.CONFIRMED,
    )
    headers = auth(data.admin)

    r = await client.get(f"{API}/users", params={"sort": "-booking_count"}, headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 4
    assert body["items"][0]["email"] == "aarati@example.com"
    assert body["items"][0]["booking_count"] == 1
    assert all("password_hash" not in u for u in body["items"])

    admins = await client.get(f"{API}/users", params={"role": "ADMIN"}, headers=headers)
    assert [u["email"] for u in admins.json()["items"]] == ["admin@kaam.np"]

    search = await client.get(f"{API}/users", params={"q": "bikash"}, headers=headers)
    assert [u["full_name"] for u in search.json()["items"]] == ["Bikash Thapa"]

    paged = await client.get(f"{API}/users", params={"page_size": 3, "page": 2}, headers=headers)
    assert paged.json()["pages"] == 2
    assert len(paged.json()["items"]) == 1


async def test_get_user(client: AsyncClient, data: Baseline) -> None:
    headers = auth(data.admin)
    r = await client.get(f"{API}/users/{data.bikash.id}", headers=headers)
    assert r.status_code == 200
    assert r.json()["booking_count"] == 0
    missing = await client.get(f"{API}/users/9999", headers=headers)
    assert missing.status_code == 404
    assert error_code(missing) == "not_found"


async def test_role_comes_from_database_not_token(client: AsyncClient, data: Baseline) -> None:
    """A token minted with an ADMIN claim for a customer must not grant admin access."""
    from app.core.security import create_access_token

    token, _ = create_access_token(data.aarati.id, "ADMIN")
    r = await client.get(f"{API}/users", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


# ---- cross-cutting -------------------------------------------------------------------------


async def test_health(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}


async def test_liveness_does_not_touch_the_database(
    client: AsyncClient, data: Baseline, monkeypatch
) -> None:
    from app.db import session as db_session

    def no_database():
        raise AssertionError("liveness must not open a database session")

    monkeypatch.setattr(db_session, "SessionLocal", no_database)
    r = await client.get(f"{API}/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_health_endpoints_skip_request_logging(
    client: AsyncClient, data: Baseline, caplog
) -> None:
    import logging

    with caplog.at_level(logging.INFO, logger="app.request"):
        assert (await client.get(f"{API}/health")).status_code == 200
        assert (await client.get(f"{API}/health/live")).status_code == 200
        assert (await client.get(f"{API}/categories")).status_code == 200

    logged = [r.getMessage() for r in caplog.records if r.name == "app.request"]
    assert len(logged) == 1
    assert f"GET {API}/categories 200" in logged[0]


async def test_unknown_route_uses_error_envelope(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/nope")
    assert r.status_code == 404
    assert r.json() == {"error": {"code": "not_found", "message": "Not Found"}}


async def test_request_id_is_echoed(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/categories", headers={"X-Request-ID": "abc-123"})
    assert r.headers["x-request-id"] == "abc-123"
    generated = await client.get(f"{API}/categories")
    assert generated.headers["x-request-id"]


async def test_query_validation_uses_error_envelope(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/services", params={"page_size": 500})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "query.page_size"


async def test_openapi_schema_is_served(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    assert f"{API}/bookings" in paths
    assert f"{API}/admin/bookings/{{booking_id}}/status" in paths
