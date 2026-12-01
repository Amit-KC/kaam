from httpx import AsyncClient

from tests.conftest import API, PASSWORD, Baseline, auth, error_code

NEW_USER = {
    "email": "  Sita.Gurung@Example.com ",
    "full_name": "Sita Gurung",
    "phone": "9801112233",
    "password": "a-strong-password",
}


async def test_register_creates_customer_and_signs_in(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(f"{API}/auth/register", json=NEW_USER)
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "sita.gurung@example.com"
    assert body["user"]["role"] == "CUSTOMER"
    assert body["token_type"] == "bearer"
    assert "password_hash" not in body["user"]
    assert {"kaam_access", "kaam_refresh", "kaam_session"} <= set(r.cookies)
    assert r.cookies["kaam_session"] == "CUSTOMER"

    me = await client.get(f"{API}/auth/me")  # cookie auth
    assert me.status_code == 200
    assert me.json()["full_name"] == "Sita Gurung"


async def test_register_cannot_choose_role(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(f"{API}/auth/register", json={**NEW_USER, "role": "ADMIN"})
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "CUSTOMER"


async def test_register_duplicate_email_is_case_insensitive(
    client: AsyncClient, data: Baseline
) -> None:
    r = await client.post(f"{API}/auth/register", json={**NEW_USER, "email": "AARATI@example.com"})
    assert r.status_code == 409
    assert error_code(r) == "email_taken"


async def test_register_validation_errors_list_fields(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(
        f"{API}/auth/register",
        json={"email": "nope", "full_name": "S", "phone": "123", "password": "short"},
    )
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "validation_error"
    fields = {d["field"] for d in err["details"]}
    assert fields == {"email", "full_name", "phone", "password"}
    phone = next(d for d in err["details"] if d["field"] == "phone")
    assert phone["message"].startswith("Enter a mobile number")


async def test_login_success_returns_token_usable_as_bearer(make_client, data: Baseline) -> None:
    c = make_client()
    creds = {"email": "Aarati@Example.com", "password": PASSWORD}
    r = await c.post(f"{API}/auth/login", json=creds)
    assert r.status_code == 200
    token = r.json()["access_token"]

    fresh = make_client()  # no cookies, header only
    me = await fresh.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "aarati@example.com"


async def test_login_failures_do_not_reveal_which_part_was_wrong(
    client: AsyncClient, data: Baseline
) -> None:
    wrong_pw = await client.post(
        f"{API}/auth/login", json={"email": "aarati@example.com", "password": "nope-nope"}
    )
    unknown = await client.post(
        f"{API}/auth/login", json={"email": "ghost@example.com", "password": "nope-nope"}
    )
    for r in (wrong_pw, unknown):
        assert r.status_code == 401
        assert error_code(r) == "invalid_credentials"
        assert r.headers["www-authenticate"] == "Bearer"
    assert wrong_pw.json() == unknown.json()


async def test_disabled_account_cannot_log_in(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(
        f"{API}/auth/login", json={"email": "disabled@example.com", "password": PASSWORD}
    )
    assert r.status_code == 403
    assert error_code(r) == "account_disabled"


async def test_disabled_account_token_is_rejected(client: AsyncClient, data: Baseline) -> None:
    r = await client.get(f"{API}/auth/me", headers=auth(data.disabled))
    assert r.status_code == 401
    assert error_code(r) == "invalid_token"


async def test_oauth2_token_endpoint_for_swagger(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(
        f"{API}/auth/token", data={"username": "admin@kaam.np", "password": PASSWORD}
    )
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"


async def test_me_requires_authentication(client: AsyncClient, data: Baseline) -> None:
    missing = await client.get(f"{API}/auth/me")
    assert missing.status_code == 401
    assert error_code(missing) == "not_authenticated"

    garbage = await client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"})
    assert garbage.status_code == 401
    assert error_code(garbage) == "invalid_token"


async def test_update_profile(client: AsyncClient, data: Baseline) -> None:
    headers = auth(data.aarati)
    r = await client.patch(
        f"{API}/auth/me", json={"full_name": "Aarati S.", "phone": "01 5550142"}, headers=headers
    )
    assert r.status_code == 200
    assert r.json()["full_name"] == "Aarati S."
    assert r.json()["phone"] == "015550142"

    cleared = await client.patch(f"{API}/auth/me", json={"phone": ""}, headers=headers)
    assert cleared.json()["phone"] is None
    assert cleared.json()["full_name"] == "Aarati S."

    bad = await client.patch(f"{API}/auth/me", json={"phone": "12"}, headers=headers)
    assert bad.status_code == 422


async def test_profile_update_cannot_change_role_or_email(
    client: AsyncClient, data: Baseline
) -> None:
    r = await client.patch(
        f"{API}/auth/me",
        json={"role": "ADMIN", "email": "x@example.com"},
        headers=auth(data.aarati),
    )
    assert r.status_code == 200
    assert r.json()["role"] == "CUSTOMER"
    assert r.json()["email"] == "aarati@example.com"


# ---- refresh tokens --------------------------------------------------------------------------


async def _login(c: AsyncClient) -> str:
    creds = {"email": "aarati@example.com", "password": PASSWORD}
    r = await c.post(f"{API}/auth/login", json=creds)
    assert r.status_code == 200
    return c.cookies["kaam_refresh"]


async def test_refresh_rotates_token(make_client, data: Baseline) -> None:
    c = make_client()
    first = await _login(c)

    r = await c.post(f"{API}/auth/refresh")
    assert r.status_code == 200
    assert r.json()["user"]["email"] == "aarati@example.com"
    second = c.cookies["kaam_refresh"]
    assert second != first

    again = await c.post(f"{API}/auth/refresh")
    assert again.status_code == 200


async def test_refresh_token_reuse_revokes_the_whole_session(make_client, data: Baseline) -> None:
    c = make_client()
    stolen = await _login(c)
    assert (await c.post(f"{API}/auth/refresh")).status_code == 200  # legit rotation

    attacker = make_client()
    reuse = await attacker.post(f"{API}/auth/refresh", headers={"Cookie": f"kaam_refresh={stolen}"})
    assert reuse.status_code == 401
    assert error_code(reuse) == "refresh_token_invalid"

    # The legitimate client's current token belonged to the same family, so it's dead too.
    victim = await c.post(f"{API}/auth/refresh")
    assert victim.status_code == 401


async def test_refresh_without_cookie(client: AsyncClient, data: Baseline) -> None:
    r = await client.post(f"{API}/auth/refresh")
    assert r.status_code == 401
    assert error_code(r) == "refresh_token_missing"


async def test_sessions_are_independent(make_client, data: Baseline) -> None:
    laptop, phone = make_client(), make_client()
    await _login(laptop)
    await _login(phone)
    assert (await laptop.post(f"{API}/auth/logout")).status_code == 204
    assert (await phone.post(f"{API}/auth/refresh")).status_code == 200


async def test_logout_revokes_refresh_and_clears_cookies(make_client, data: Baseline) -> None:
    c = make_client()
    token = await _login(c)
    r = await c.post(f"{API}/auth/logout")
    assert r.status_code == 204
    assert "kaam_access" not in c.cookies
    assert "kaam_refresh" not in c.cookies

    replay = make_client()
    after = await replay.post(f"{API}/auth/refresh", headers={"Cookie": f"kaam_refresh={token}"})
    assert after.status_code == 401


async def test_logout_without_session_is_harmless(client: AsyncClient, data: Baseline) -> None:
    assert (await client.post(f"{API}/auth/logout")).status_code == 204
