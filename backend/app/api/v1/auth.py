from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, SessionDep
from app.core.cookies import REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.models import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, TokenResponse
from app.schemas.common import error_responses
from app.schemas.user import UserRead, UserUpdate, normalize_email
from app.services.auth_service import AuthService, TokenPair

router = APIRouter(prefix="/auth", tags=["auth"])


def get_auth_service(session: SessionDep) -> AuthService:
    return AuthService(session)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def client_ip(request: Request) -> str | None:
    # Uvicorn runs with --proxy-headers, so this is the X-Forwarded-For address from the proxy.
    return request.client.host if request.client else None


def _auth_response(response: Response, user: User, tokens: TokenPair) -> AuthResponse:
    set_auth_cookies(
        response,
        access_token=tokens.access_token,
        access_expires_in=tokens.expires_in,
        refresh_token=tokens.refresh_token,
        refresh_expires_at=tokens.refresh_expires_at,
        role=user.role.value,
    )
    return AuthResponse(
        access_token=tokens.access_token,
        expires_in=tokens.expires_in,
        user=UserRead.model_validate(user),
    )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=AuthResponse,
    summary="Create a customer account and sign in",
    responses=error_responses(409, 422),
)
async def register(data: RegisterRequest, response: Response, auth: AuthServiceDep):
    user, tokens = await auth.register(data)
    return _auth_response(response, user, tokens)


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Sign in with email and password",
    description="Sets httpOnly auth cookies and also returns the access token for API clients.",
    responses=error_responses(401, 403, 422, 429),
)
async def login(data: LoginRequest, request: Request, response: Response, auth: AuthServiceDep):
    user, tokens = await auth.login(data.email, data.password, client_ip(request))
    return _auth_response(response, user, tokens)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="OAuth2 password flow (used by the Swagger Authorize button)",
    description="`username` is the account email.",
    responses=error_responses(401, 403, 429),
)
async def token(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    response: Response,
    auth: AuthServiceDep,
):
    user, tokens = await auth.login(
        normalize_email(form.username), form.password, client_ip(request)
    )
    _auth_response(response, user, tokens)
    return TokenResponse(access_token=tokens.access_token, expires_in=tokens.expires_in)


@router.post(
    "/refresh",
    response_model=AuthResponse,
    summary="Rotate the refresh token and issue a new access token",
    description="Reads the refresh token from its httpOnly cookie.",
    responses=error_responses(401),
)
async def refresh(request: Request, response: Response, auth: AuthServiceDep):
    user, tokens = await auth.refresh(request.cookies.get(REFRESH_COOKIE))
    return _auth_response(response, user, tokens)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke the current session and clear auth cookies",
)
async def logout(request: Request, auth: AuthServiceDep) -> Response:
    await auth.logout(request.cookies.get(REFRESH_COOKIE))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_auth_cookies(response)
    return response


@router.get(
    "/me",
    response_model=UserRead,
    summary="Get the signed-in user's profile",
    responses=error_responses(401),
)
async def get_me(user: CurrentUser):
    return user


@router.patch(
    "/me",
    response_model=UserRead,
    summary="Update the signed-in user's name or phone",
    responses=error_responses(401, 422),
)
async def update_me(data: UserUpdate, user: CurrentUser, auth: AuthServiceDep):
    return await auth.update_profile(user, data)
