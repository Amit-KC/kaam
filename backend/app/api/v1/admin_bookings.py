from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from app.api.deps import AdminUser, PaginationDep, SessionDep, require_admin
from app.api.v1.bookings import queue_live_update, queue_notification
from app.core.exceptions import InvalidInputError
from app.models import BookingStatus
from app.repositories.booking_repository import BookingFilters
from app.schemas.booking import (
    BookingAdminListItem,
    BookingDetail,
    BookingStatusUpdate,
    StatusCounts,
)
from app.schemas.common import Page, error_responses
from app.services.booking_service import BookingService

router = APIRouter(
    prefix="/admin/bookings",
    tags=["bookings (admin)"],
    dependencies=[Depends(require_admin)],
    responses=error_responses(401, 403),
)

AdminBookingSort = Literal[
    "scheduled_start", "-scheduled_start", "created_at", "-created_at",
    "id", "-id", "status", "-status", "price", "-price",
]  # fmt: skip


class BookingFilterParams:
    def __init__(
        self,
        status: Annotated[
            list[BookingStatus], Query(description="Repeat to match several statuses")
        ] = [],  # noqa: B006
        date_from: Annotated[
            date | None, Query(description="Scheduled on or after (local)")
        ] = None,
        date_to: Annotated[date | None, Query(description="Scheduled on or before (local)")] = None,
        q: Annotated[
            str | None,
            Query(max_length=100, description="Booking ref (BK-0142), customer, or service"),
        ] = None,
        service_id: int | None = None,
        technician_id: int | None = None,
        customer_id: int | None = None,
    ) -> None:
        if date_from and date_to and date_from > date_to:
            raise InvalidInputError(
                details=[{"field": "query.date_from", "message": "Must be on or before date_to"}]
            )
        self.filters = BookingFilters(
            customer_id=customer_id,
            statuses=sorted(set(status)),
            date_from=date_from,
            date_to=date_to,
            search=q.strip() or None if q else None,
            service_id=service_id,
            technician_id=technician_id,
        )


FiltersDep = Annotated[BookingFilterParams, Depends()]


@router.get(
    "",
    response_model=Page[BookingAdminListItem],
    summary="List all bookings",
    responses=error_responses(422),
)
async def list_bookings(
    params: FiltersDep,
    session: SessionDep,
    pagination: PaginationDep,
    sort: AdminBookingSort = "-scheduled_start",
):
    return await BookingService(session).list_for_admin(
        params.filters, sort=sort, page=pagination.page, page_size=pagination.page_size
    )


@router.get(
    "/status-counts",
    response_model=StatusCounts,
    summary="Booking counts per status",
    description="Uses the same filters as the list (the `status` filter is ignored), so the "
    "counts can label status filter chips.",
)
async def booking_status_counts(params: FiltersDep, session: SessionDep):
    return await BookingService(session).status_counts(params.filters)


@router.get(
    "/{booking_id}",
    response_model=BookingDetail,
    summary="Get any booking with its status history",
    responses=error_responses(404),
)
async def get_booking(booking_id: int, admin: AdminUser, session: SessionDep):
    return await BookingService(session).get_for_user(booking_id, admin)


@router.patch(
    "/{booking_id}/status",
    response_model=BookingDetail,
    summary="Move a booking to its next status",
    description=(
        "Allowed: PENDING â†’ CONFIRMED | CANCELLED, CONFIRMED â†’ IN_PROGRESS | CANCELLED, "
        "IN_PROGRESS â†’ COMPLETED. COMPLETED and CANCELLED are final. Invalid transitions return "
        "422 `invalid_transition`; a stale `expected_status` returns 409 `booking_modified`."
    ),
    responses=error_responses(404, 409, 422),
)
async def update_booking_status(
    booking_id: int,
    data: BookingStatusUpdate,
    admin: AdminUser,
    session: SessionDep,
    tasks: BackgroundTasks,
):
    detail, event = await BookingService(session).update_status(booking_id, admin, data)
    queue_notification(tasks, event)
    queue_live_update(
        tasks, detail, "cancelled" if detail.status == BookingStatus.CANCELLED else "status_changed"
    )
    return detail
