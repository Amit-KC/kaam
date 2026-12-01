import logging
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BusinessRuleError,
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PermissionDeniedError,
)
from app.domain.booking_rules import (
    CUSTOMER_CANCELLABLE,
    allowed_transitions,
    customer_cancel_blocked_reason,
    ensure_transition,
)
from app.models import Booking, BookingStatus, BookingStatusHistory, User
from app.repositories.booking_repository import SCOPE_STATUSES, BookingFilters, BookingRepository
from app.repositories.service_repository import ServiceRepository
from app.schemas.booking import (
    BookingAdminListItem,
    BookingCreate,
    BookingDetail,
    BookingPermissions,
    BookingRead,
    BookingScope,
    BookingStatusUpdate,
    CustomerBookingSummary,
    StatusCounts,
)
from app.schemas.common import Page
from app.services.availability_service import TZ, AvailabilityService, ServiceSpec, now_local

logger = logging.getLogger(__name__)

TECHNICIAN_OVERLAP = "ex_bookings_technician_no_overlap"
CUSTOMER_OVERLAP = "ex_bookings_customer_no_overlap"


def _constraint_name(exc: IntegrityError) -> str | None:
    orig = exc.orig
    for candidate in (orig, getattr(orig, "__cause__", None)):
        name = getattr(candidate, "constraint_name", None)
        if name:
            return name
    return None


@dataclass(frozen=True)
class NotificationEvent:
    email: str
    ref: str
    when: str
    event: str | BookingStatus


class BookingService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.bookings = BookingRepository(session)
        self.services = ServiceRepository(session)
        self.availability = AvailabilityService(session)

    # ---- customer ------------------------------------------------------------

    async def create(
        self, customer: User, data: BookingCreate
    ) -> tuple[BookingDetail, NotificationEvent]:
        if customer.is_admin:
            raise PermissionDeniedError(
                "Admin accounts can't book services. Sign in as a customer.",
                code="admins_cannot_book",
            )

        service = await self.services.get(data.service_id)
        if service is None or not service.is_active:
            raise InvalidInputError(
                "This service isn't taking bookings right now.",
                code="service_unavailable",
                details=[{"field": "service_id", "message": "Service unavailable"}],
            )
        if not await self.bookings.area_exists(data.area_id):
            raise InvalidInputError(
                "Pick an area from the list.",
                code="invalid_area",
                details=[{"field": "area_id", "message": "Unknown area"}],
            )

        spec = ServiceSpec(service.id, service.category_id, service.duration_minutes)
        start = self.availability.validate_start(data.scheduled_start, spec.duration_minutes)
        end = start + timedelta(minutes=spec.duration_minutes)
        slot_label = start.strftime("%H:%M")
        slot_taken = ConflictError(
            f"Someone just booked {slot_label}. Pick another time.", code="slot_unavailable"
        )

        # Serialise bookings for the same local day. Without this, two transactions inserting
        # conflicting rows at once can each wait on the other inside the exclusion constraint
        # check (it has no speculative insertion) and one fails with a deadlock. With it, the
        # availability read below sees every committed booking for the day, and a single lock per
        # transaction can't deadlock. Booking transactions are a few milliseconds long.
        await self.bookings.lock_day(start.date())
        candidates = await self.availability.free_technicians(spec, start)
        booking: Booking | None = None
        # Try free technicians in order. If a booking written outside this path took one, the
        # exclusion constraint rejects our insert inside a savepoint and we move on to the next.
        for technician_id in candidates:
            booking = await self._insert_for_technician(
                Booking(
                    customer_id=customer.id,
                    service_id=service.id,
                    technician_id=technician_id,
                    area_id=data.area_id,
                    address_line=data.address_line,
                    notes=data.notes or None,
                    scheduled_start=start,
                    scheduled_end=end,
                    status=BookingStatus.PENDING,
                    price=service.price,
                )
            )
            if booking is not None:
                break

        if booking is None:
            raise slot_taken

        self.session.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=None,
                to_status=BookingStatus.PENDING,
                changed_by_id=customer.id,
            )
        )
        await self.session.commit()
        logger.info(
            "Booking created id=%s customer_id=%s technician_id=%s",
            booking.id,
            customer.id,
            booking.technician_id,
        )
        detail = await self._detail(booking.id, customer)
        return detail, self._event(detail.reference, customer.email, booking, "created")

    async def list_for_customer(
        self, customer: User, scope: BookingScope, *, page: int, page_size: int
    ) -> Page[BookingRead]:
        filters = BookingFilters(
            customer_id=customer.id, statuses=list(SCOPE_STATUSES.get(scope, ()))
        )
        sort = "scheduled_start" if scope == "upcoming" else "-scheduled_start"
        rows, total = await self.bookings.search(filters, sort=sort, page=page, page_size=page_size)
        return Page.build([BookingRead.model_validate(b) for b in rows], total, page, page_size)

    async def summary_for_customer(self, customer: User) -> CustomerBookingSummary:
        counts = await self.bookings.status_counts(BookingFilters(customer_id=customer.id))
        nxt = await self.bookings.next_upcoming_for_customer(customer.id)
        return CustomerBookingSummary(
            upcoming=sum(counts.get(s, 0) for s in SCOPE_STATUSES["upcoming"]),
            past=counts.get(BookingStatus.COMPLETED, 0),
            cancelled=counts.get(BookingStatus.CANCELLED, 0),
            next_booking=BookingRead.model_validate(nxt) if nxt else None,
        )

    async def get_for_user(self, booking_id: int, user: User) -> BookingDetail:
        return await self._detail(booking_id, user)

    async def cancel_by_customer(
        self, booking_id: int, customer: User, reason: str | None
    ) -> tuple[BookingDetail, NotificationEvent]:
        booking = await self.bookings.get(booking_id, for_update=True)
        # Someone else's booking looks exactly like a missing one: no existence leak.
        if booking is None or booking.customer_id != customer.id:
            raise NotFoundError("Booking not found.")
        blocked = customer_cancel_blocked_reason(booking.status)
        if blocked:
            raise BusinessRuleError(blocked, code="not_cancellable")
        await self._apply_transition(booking, BookingStatus.CANCELLED, customer, reason)
        detail = await self._detail(booking.id, customer)
        return detail, self._event(
            detail.reference, customer.email, booking, BookingStatus.CANCELLED
        )

    # ---- admin ---------------------------------------------------------------

    async def list_for_admin(
        self, filters: BookingFilters, *, sort: str, page: int, page_size: int
    ) -> Page[BookingAdminListItem]:
        rows, total = await self.bookings.search(filters, sort=sort, page=page, page_size=page_size)
        items = [BookingAdminListItem.model_validate(b) for b in rows]
        return Page.build(items, total, page, page_size)

    async def status_counts(self, filters: BookingFilters) -> StatusCounts:
        counts = await self.bookings.status_counts(filters)
        return StatusCounts(**{s.value: n for s, n in counts.items()}, total=sum(counts.values()))

    async def update_status(
        self, booking_id: int, admin: User, data: BookingStatusUpdate
    ) -> tuple[BookingDetail, NotificationEvent]:
        booking = await self.bookings.get(booking_id, for_update=True)
        if booking is None:
            raise NotFoundError("Booking not found.")
        if data.expected_status is not None and data.expected_status != booking.status:
            raise ConflictError(
                "This booking was already updated. Refresh to see its current status.",
                code="booking_modified",
                details={"current_status": booking.status},
            )
        ensure_transition(booking.status, data.status)
        if data.status in (BookingStatus.IN_PROGRESS, BookingStatus.COMPLETED):
            scheduled_day = booking.scheduled_start.astimezone(TZ).date()
            if now_local().date() < scheduled_day:
                raise BusinessRuleError(
                    "Jobs can't be started or completed before their scheduled day.",
                    code="too_early",
                )

        await self._apply_transition(booking, data.status, admin, data.note)
        detail = await self._detail(booking.id, admin)
        return detail, self._event(detail.reference, booking.customer.email, booking, data.status)

    # ---- helpers -------------------------------------------------------------

    async def _insert_for_technician(self, booking: Booking) -> Booking | None:
        """Insert inside a savepoint. Returns None if the technician was taken concurrently."""
        try:
            async with self.session.begin_nested():
                self.bookings.add(booking)
                await self.session.flush()
        except IntegrityError as exc:
            constraint = _constraint_name(exc)
            if constraint == CUSTOMER_OVERLAP:
                raise ConflictError(
                    "You already have a booking that overlaps this time.",
                    code="customer_overlap",
                ) from exc
            if constraint == TECHNICIAN_OVERLAP:
                logger.info("Technician %s taken concurrently, trying next", booking.technician_id)
                return None
            raise
        return booking

    async def _apply_transition(
        self, booking: Booking, target: BookingStatus, actor: User, note: str | None
    ) -> None:
        previous = booking.status
        booking.status = target
        booking.status_changed_at = now_local()
        self.session.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=previous,
                to_status=target,
                changed_by_id=actor.id,
                note=note or None,
            )
        )
        await self.session.commit()
        logger.info(
            "Booking status changed id=%s %s->%s by user_id=%s",
            booking.id,
            previous,
            target,
            actor.id,
        )

    async def _detail(self, booking_id: int, viewer: User) -> BookingDetail:
        booking = await self.bookings.get(booking_id)
        if booking is None or (not viewer.is_admin and booking.customer_id != viewer.id):
            raise NotFoundError("Booking not found.")
        if viewer.is_admin:
            allowed = allowed_transitions(booking.status)
            can_cancel = BookingStatus.CANCELLED in allowed
            blocked = None if can_cancel else "This booking can no longer be cancelled."
        else:
            can_cancel = booking.status in CUSTOMER_CANCELLABLE
            allowed = [BookingStatus.CANCELLED] if can_cancel else []
            blocked = customer_cancel_blocked_reason(booking.status)
        detail = BookingDetail.model_validate(
            {
                **BookingAdminListItem.model_validate(booking).model_dump(),
                "status_history": booking.status_history,
                "permissions": BookingPermissions(
                    allowed_transitions=allowed,
                    can_cancel=can_cancel,
                    cancel_blocked_reason=blocked,
                ),
            }
        )
        return detail

    @staticmethod
    def _event(
        ref: str, email: str, booking: Booking, event: str | BookingStatus
    ) -> NotificationEvent:
        when = booking.scheduled_start.astimezone(TZ)
        return NotificationEvent(
            email=email, ref=ref, when=f"{when:%a} {when.day} {when:%b}, {when:%H:%M}", event=event
        )
