import pytest
from httpx import AsyncClient
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core.config import settings
from app.core.rate_limit import login_throttle
from tests.conftest import API, PASSWORD, Baseline, error_code

URL = f"{API}/auth/login"


async def _attempt(client: AsyncClient, email: str = "aarati@example.com", password: str = "wrong"):
    return await client.post(URL, json={"email": email, "password": password})


@pytest.fixture(autouse=True)
async def _redis_required(data: Baseline) -> None:
    try:
        await login_throttle._redis.ping()  # type: ignore[union-attr]
    except Exception:
        pytest.skip("Redis not available")


async def test_repeated_failures_lock_the_email(client: AsyncClient, data: Baseline) -> None:
    for _ in range(settings.login_max_failures):
        assert (await _attempt(client)).status_code == 401

    blocked = await _attempt(client)
    assert blocked.status_code == 429
    assert error_code(blocked) == "too_many_requests"
    retry_after = int(blocked.headers["retry-after"])
    assert 0 < retry_after <= settings.login_failure_window_seconds
    assert blocked.json()["error"]["details"] == {"retry_after": retry_after}
    assert "Try again in 15 minutes" in blocked.json()["error"]["message"]

    # Even the right password is refused until the window passes.
    correct = await _attempt(client, password=PASSWORD)
    assert correct.status_code == 429

    # Other accounts are unaffected.
    assert (await _attempt(client, "bikash@example.com", PASSWORD)).status_code == 200


async def test_email_matching_is_case_insensitive(client: AsyncClient, data: Baseline) -> None:
    for i in range(settings.login_max_failures):
        email = "AARATI@example.com" if i % 2 else "aarati@example.com"
        await _attempt(client, email)
    assert (await _attempt(client, "Aarati@Example.com")).status_code == 429


async def test_successful_sign_in_resets_the_count(client: AsyncClient, data: Baseline) -> None:
    for _ in range(settings.login_max_failures - 1):
        await _attempt(client)
    assert (await _attempt(client, password=PASSWORD)).status_code == 200
    for _ in range(settings.login_max_failures - 1):
        assert (await _attempt(client)).status_code == 401


async def test_swagger_token_endpoint_is_throttled_too(client: AsyncClient, data: Baseline) -> None:
    for _ in range(settings.login_max_failures):
        await client.post(f"{API}/auth/token", data={"username": "admin@kaam.np", "password": "x"})
    r = await client.post(f"{API}/auth/token", data={"username": "admin@kaam.np", "password": "x"})
    assert r.status_code == 429


async def test_per_ip_limit_across_accounts(
    client: AsyncClient, data: Baseline, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "login_max_failures_per_ip", 3)
    for email in ("a1@example.com", "a2@example.com", "a3@example.com"):
        assert (await _attempt(client, email)).status_code == 401
    # A fresh email from the same client is now blocked by the IP counter.
    assert (await _attempt(client, "a4@example.com")).status_code == 429


class BrokenRedis:
    async def _fail(self, *args, **kwargs):
        raise RedisConnectionError("Connection refused")

    mget = ttl = delete = _fail

    def pipeline(self, *args, **kwargs):
        raise RedisConnectionError("Connection refused")


async def test_sign_in_still_works_when_redis_is_down(
    client: AsyncClient, data: Baseline, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(login_throttle, "_redis", BrokenRedis())
    for _ in range(settings.login_max_failures + 2):
        assert (await _attempt(client)).status_code == 401
    assert (await _attempt(client, password=PASSWORD)).status_code == 200
