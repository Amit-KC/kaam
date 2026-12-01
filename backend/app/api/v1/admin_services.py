from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import AdminUser, PaginationDep, SessionDep, require_admin
from app.api.v1.catalog import build_filters
from app.schemas.catalog import ServiceAdminRead, ServiceCreate, ServiceUpdate
from app.schemas.common import Page, error_responses
from app.services.catalog_service import CatalogService

router = APIRouter(
    prefix="/admin/services",
    tags=["services (admin)"],
    dependencies=[Depends(require_admin)],
    responses=error_responses(401, 403),
)

AdminServiceSort = Literal[
    "name", "-name", "price", "-price", "duration", "-duration",
    "created_at", "-created_at", "booking_count", "-booking_count", "category", "-category",
]  # fmt: skip


@router.get(
    "",
    response_model=Page[ServiceAdminRead],
    summary="List all services, including inactive ones, with booking counts",
)
async def list_services(
    session: SessionDep,
    pagination: PaginationDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    category: Annotated[list[str], Query()] = [],  # noqa: B006
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    is_active: bool | None = None,
    sort: AdminServiceSort = "category",
):
    filters = build_filters(q, category, min_price, max_price)
    filters.is_active = is_active
    return await CatalogService(session).list_admin(
        filters, sort=sort, page=pagination.page, page_size=pagination.page_size
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ServiceAdminRead,
    summary="Create a service",
    responses=error_responses(409, 422),
)
async def create_service(data: ServiceCreate, admin: AdminUser, session: SessionDep):
    return await CatalogService(session).create(data, admin)


@router.get(
    "/{service_id}",
    response_model=ServiceAdminRead,
    summary="Get any service",
    responses=error_responses(404),
)
async def get_service(service_id: int, session: SessionDep):
    return await CatalogService(session).get_admin(service_id)


@router.patch(
    "/{service_id}",
    response_model=ServiceAdminRead,
    summary="Update a service (details, pricing, or availability)",
    description="Send only the fields to change. `is_active: false` hides it from customers.",
    responses=error_responses(404, 409, 422),
)
async def update_service(
    service_id: int, data: ServiceUpdate, admin: AdminUser, session: SessionDep
):
    return await CatalogService(session).update(service_id, data, admin)


@router.delete(
    "/{service_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a service with no bookings",
    description="Services with bookings can't be deleted (409 `service_has_bookings`). "
    "Deactivate them instead so booking history stays intact.",
    responses=error_responses(404, 409),
)
async def delete_service(service_id: int, admin: AdminUser, session: SessionDep) -> Response:
    await CatalogService(session).delete(service_id, admin)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
