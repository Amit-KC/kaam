from fastapi import APIRouter, BackgroundTasks, status

from app.api.deps import CurrentUser, PaginationDep, SessionDep
from app.core.events import booking_event, event_hub
from app.schemas.booking import (
    BookingCancel,
    BookingCreate,
    BookingDetail,
    BookingRead,
    BookingScope,
    CustomerBookingSummary,
)
from app.schemas.common import Page, error_responses
from app.services.booking_service import BookingService, NotificationEvent
from app.services.notifications import notify_customer

router = APIRouter(prefix="/bookings", tags=["bookings"], responses=error_responses(401))


def queue_live_update(tasks: BackgroundTasks, detail: BookingDetail, kind: str) -> None:
    """Push the change to connected WebSocket clients once the response has been sent."""
    tasks.add_task(
        event_hub.publish,
        booking_event(
            kind,
            booking_id=detail.id,
            reference=detail.reference,
            status=detail.status.value,
            customer_id=detail.customer.id,
            service=detail.service.name,
        ),
    )


def queue_notification(tasks: BackgroundTasks, event: NotificationEvent) -> None:
    tasks.add_task(
        notify_customer, email=event.email, ref=event.ref, when=event.when, event=event.event
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingDetail,
    summary="Book a service",
    description=(
        "Creates a PENDING booking and assigns a free technician skilled in the service's "
        "category. Returns 409 `slot_unavailable` if every technician is taken for that slot "
        "(including by a concurrent request), and 409 `customer_overlap` if you already have a "
        "booking at that time."
    ),
    responses=error_responses(403, 409, 422),
)
async def create_booking(
    data: BookingCreate, user: CurrentUser, session: SessionDep, tasks: BackgroundTasks
):
    detail, event = await BookingService(session).create(user, data)
    queue_notification(tasks, event)
    queue_live_update(tasks, detail, "created")
    return detail


@router.get(
    "",
    response_model=Page[BookingRead],
    summary="List your bookings",
    description="`upcoming`: pending, confirmed, and in progress (soonest first). "
    "`past`: completed (latest first). `cancelled`: cancelled (latest first).",
)
async def list_my_bookings(
    user: CurrentUser,
    session: SessionDep,
    pagination: PaginationDep,
    scope: BookingScope = "upcoming",
):
    return await BookingService(session).list_for_customer(
        user, scope, page=pagination.page, page_size=pagination.page_size
    )


@router.get(
    "/summary",
    response_model=CustomerBookingSummary,
    summary="Counts per tab and your next visit",
)
async def my_booking_summary(user: CurrentUser, session: SessionDep):
    return await BookingService(session).summary_for_customer(user)


@router.get(
    "/{booking_id}",
    response_model=BookingDetail,
    summary="Get one of your bookings",
    description="Bookings owned by other customers return 404.",
    responses=error_responses(404),
)
async def get_my_booking(booking_id: int, user: CurrentUser, session: SessionDep):
    return await BookingService(session).get_for_user(booking_id, user)


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingDetail,
    summary="Cancel one of your bookings",
    description="Only PENDING or CONFIRMED bookings can be cancelled by the customer.",
    responses=error_responses(404, 422),
)
async def cancel_my_booking(
    booking_id: int,
    user: CurrentUser,
    session: SessionDep,
    tasks: BackgroundTasks,
    data: BookingCancel | None = None,
):
    detail, event = await BookingService(session).cancel_by_customer(
        booking_id, user, data.reason if data else None
    )
    queue_notification(tasks, event)
    queue_live_update(tasks, detail, "cancelled")
    return detail
