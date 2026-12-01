from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import AdminUser, PaginationDep, SessionDep
from app.core.exceptions import NotFoundError
from app.models import UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.common import Page, error_responses
from app.schemas.user import UserAdminRead

router = APIRouter(prefix="/users", tags=["users (admin)"])

UserSort = Literal[
    "created_at", "-created_at", "full_name", "-full_name", "email", "-email",
    "booking_count", "-booking_count",
]  # fmt: skip


@router.get(
    "",
    response_model=Page[UserAdminRead],
    summary="List users with their booking counts",
    responses=error_responses(401, 403),
)
async def list_users(
    _: AdminUser,
    session: SessionDep,
    pagination: PaginationDep,
    role: UserRole | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Search name or email")] = None,
    sort: UserSort = "-created_at",
):
    rows, total = await UserRepository(session).list_with_booking_counts(
        page=pagination.page,
        page_size=pagination.page_size,
        sort=sort,
        role=role,
        search=q,
    )
    items = [
        UserAdminRead.model_validate(user).model_copy(update={"booking_count": count})
        for user, count in rows
    ]
    return Page.build(items, total, pagination.page, pagination.page_size)


@router.get(
    "/{user_id}",
    response_model=UserAdminRead,
    summary="Get one user",
    responses=error_responses(401, 403, 404),
)
async def get_user(user_id: int, _: AdminUser, session: SessionDep):
    repo = UserRepository(session)
    user = await repo.get(user_id)
    if user is None:
        raise NotFoundError("User not found.")
    count = await repo.booking_count(user_id)
    return UserAdminRead.model_validate(user).model_copy(update={"booking_count": count})
