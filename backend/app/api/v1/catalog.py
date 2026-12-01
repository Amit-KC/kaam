from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from app.api.deps import PaginationDep, SessionDep
from app.core.exceptions import InvalidInputError
from app.repositories.service_repository import ServiceFilters
from app.schemas.booking import DaySlots
from app.schemas.catalog import (
    AreaRead,
    CategoryRead,
    ServiceListItem,
    ServicePublicDetail,
)
from app.schemas.common import Page, error_responses
from app.services.catalog_service import CatalogService

router = APIRouter(tags=["catalogue"])

PublicServiceSort = Literal["recommended", "price", "-price", "name", "-name"]


def _cache_header(response: Response, hit: bool) -> None:
    response.headers["X-Cache"] = "HIT" if hit else "MISS"


def build_filters(
    q: str | None,
    category: list[str],
    min_price: Decimal | None,
    max_price: Decimal | None,
) -> ServiceFilters:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise InvalidInputError(
            details=[{"field": "query.min_price", "message": "Must be less than max_price"}]
        )
    return ServiceFilters(
        search=q.strip() or None if q else None,
        category_slugs=sorted({c.strip().lower() for c in category if c.strip()}),
        min_price=min_price,
        max_price=max_price,
    )


@router.get("/categories", response_model=list[CategoryRead], summary="List service categories")
async def list_categories(session: SessionDep, response: Response):
    data, hit = await CatalogService(session).list_categories()
    _cache_header(response, hit)
    return data


@router.get("/areas", response_model=list[AreaRead], summary="List service areas")
async def list_areas(session: SessionDep, response: Response):
    data, hit = await CatalogService(session).list_areas()
    _cache_header(response, hit)
    return data


@router.get(
    "/services",
    response_model=Page[ServiceListItem],
    summary="Browse active services",
    description=(
        "Search, filter, sort, and paginate the active catalogue. Responses are cached in Redis "
        "and invalidated whenever an admin changes a service (see the `X-Cache` header)."
    ),
    responses=error_responses(422),
)
async def list_services(
    session: SessionDep,
    response: Response,
    pagination: PaginationDep,
    q: Annotated[str | None, Query(max_length=100, description="Search text")] = None,
    category: Annotated[list[str], Query(description="Category slug; repeat for several")] = [],  # noqa: B006
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    available_today: Annotated[
        bool, Query(description="Only services with a free technician slot left today")
    ] = False,
    sort: PublicServiceSort = "recommended",
):
    filters = build_filters(q, category, min_price, max_price)
    data, hit = await CatalogService(session).list_public(
        filters,
        sort=sort,
        page=pagination.page,
        page_size=pagination.page_size,
        available_today=available_today,
    )
    _cache_header(response, hit)
    return data


@router.get(
    "/services/{service_ref}",
    response_model=ServicePublicDetail,
    summary="Get an active service by id or slug",
    description="Includes `next_available_at`, the earliest slot with a free technician.",
    responses=error_responses(404),
)
async def get_service(service_ref: str, session: SessionDep, response: Response):
    data, hit = await CatalogService(session).get_public(service_ref.lower())
    _cache_header(response, hit)
    return data


@router.get(
    "/services/{service_ref}/slots",
    response_model=DaySlots,
    summary="Time slots for a service on a given day",
    description=(
        "Each slot is `available` when at least one active technician skilled in the service's "
        "category is free for the whole duration. Unavailable slots carry a `reason`: `past` "
        "(too soon to book) or `full` (every technician is booked)."
    ),
    responses=error_responses(404, 422),
)
async def service_slots(
    service_ref: str,
    session: SessionDep,
    day: Annotated[date, Query(alias="date", description="Local date, YYYY-MM-DD")],
):
    return await CatalogService(session).day_slots(service_ref.lower(), day)
