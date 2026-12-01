from datetime import UTC, datetime

from fastapi import Response

from app.core.config import settings

ACCESS_COOKIE = "kaam_access"
REFRESH_COOKIE = "kaam_refresh"
# Non-secret hint for the frontend's route guard (logged in + role). The API never trusts it.
SESSION_HINT_COOKIE = "kaam_session"

REFRESH_COOKIE_PATH = f"{settings.api_v1_prefix}/auth"


def _base() -> dict[str, object]:
    return {
        "secure": settings.cookie_secure,
        "samesite": settings.cookie_samesite,
        "domain": settings.cookie_domain,
    }


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    access_expires_in: int,
    refresh_token: str,
    refresh_expires_at: datetime,
    role: str,
) -> None:
    refresh_max_age = max(int((refresh_expires_at - datetime.now(UTC)).total_seconds()), 0)
    response.set_cookie(
        ACCESS_COOKIE, access_token, max_age=access_expires_in, httponly=True, path="/", **_base()
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=refresh_max_age,
        httponly=True,
        path=REFRESH_COOKIE_PATH,
        **_base(),
    )
    response.set_cookie(
        SESSION_HINT_COOKIE, role, max_age=refresh_max_age, httponly=True, path="/", **_base()
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/", httponly=True, **_base())
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH, httponly=True, **_base())
    response.delete_cookie(SESSION_HINT_COOKIE, path="/", httponly=True, **_base())
