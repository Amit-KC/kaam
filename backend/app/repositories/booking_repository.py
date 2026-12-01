import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import (
    ACTIVE_BOOKING_STATUSES,
    Area,
    Booking,
    BookingStatus,
    BookingStatusHistory,
    Service,
    User,
)
from app.repositories.base import count_rows, page_bounds, sort_clause
from app.services.availability_service import day_bounds

# Advisory lock namespace for booking inserts (two-key form: namespace, day ordinal).
BOOKING_DAY_LOCK = 0x4B41414D  # "KAAM"

_REF_RE = re.compile(r"^(?:bk-?)?0*(\d{1,9})$", re.IGNORECASE)

SCOPE_STATUSES: dict[str, tuple[BookingStatus, ...]] = {
    "upcoming": ACTIVE_BOOKING_STATUSES,
    "past": (BookingStatus.COMPLETED,),
    "cancelled": (BookingStatus.CANCELLED,),
}


@dataclass
class BookingFilters:
    customer_id: int | None = None
    statuses: list[BookingStatus] = field(default_factory=list)
    date_from: date | None = None
    date_to: date | None = None
    search: str | None = None
    service_id: int | None = None
    technician_id: int | None = None


def _with_relations(stmt: Select[Any]) -> Select[Any]:
    return stmt.options(
        joinedload(Booking.service).joinedload(Service.category),
        joinedload(Booking.area),
        joinedload(Booking.technician),
        joinedload(Booking.customer),
    )


class BookingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def add(self, booking: Booking) -> Booking:
        self.session.add(booking)
        return booking

    async def get(
        self, booking_id: int, *, for_update: bool = False, with_history: bool = True
    ) -> Booking | None:
        stmt = _with_relations(select(Booking).where(Booking.id == booking_id))
        if with_history:
            stmt = stmt.options(
                selectinload(Booking.status_history).joinedload(BookingStatusHistory.changed_by)
            )
        if for_update:
            # Lock only the booking row; concurrent status changes queue up behind this one.
            stmt = stmt.with_for_update(of=Booking)
        stmt = stmt.execution_options(populate_existing=True)
        return (await self.session.execute(stmt)).unique().scalar_one_or_none()

    async def search(
        self, filters: BookingFilters, *, sort: str, page: int, page_size: int
    ) -> tuple[list[Booking], int]:
        stmt = self._apply_filters(select(Booking), filters)
        total = await count_rows(self.session, stmt)
        columns = {
            "scheduled_start": Booking.scheduled_start,
            "created_at": Booking.created_at,
            "status": Booking.status,
            "id": Booking.id,
            "price": Booking.price,
        }
        offset, limit = page_bounds(page, page_size)
        stmt = (
            _with_relations(stmt)
            .order_by(*sort_clause(sort, columns), Booking.id)
            .offset(offset)
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).unique().scalars()), total

    async def status_counts(self, filters: BookingFilters) -> dict[BookingStatus, int]:
        stmt = self._apply_filters(
            select(Booking.status, func.count(Booking.id)), filters, include_status=False
        ).group_by(Booking.status)
        return {status: n for status, n in (await self.session.execute(stmt)).all()}

    async def next_upcoming_for_customer(self, customer_id: int) -> Booking | None:
        stmt = _with_relations(
            select(Booking)
            .where(
                Booking.customer_id == customer_id,
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            )
            .order_by(Booking.scheduled_start)
            .limit(1)
        )
        return (await self.session.execute(stmt)).unique().scalar_one_or_none()

    async def area_exists(self, area_id: int) -> bool:
        return await self.session.get(Area, area_id) is not None

    async def lock_day(self, day: date) -> None:
        """Transaction-scoped advisory lock serialising booking inserts for one local day."""
        await self.session.execute(
            select(func.pg_advisory_xact_lock(BOOKING_DAY_LOCK, day.toordinal()))
        )

    @staticmethod
    def _apply_filters(
        stmt: Select[Any], f: BookingFilters, *, include_status: bool = True
    ) -> Select[Any]:
        if f.customer_id is not None:
            stmt = stmt.where(Booking.customer_id == f.customer_id)
        if include_status and f.statuses:
            stmt = stmt.where(Booking.status.in_(f.statuses))
        if f.date_from is not None:
            stmt = stmt.where(Booking.scheduled_start >= day_bounds(f.date_from)[0])
        if f.date_to is not None:
            stmt = stmt.where(Booking.scheduled_start < day_bounds(f.date_to)[1])
        if f.service_id is not None:
            stmt = stmt.where(Booking.service_id == f.service_id)
        if f.technician_id is not None:
            stmt = stmt.where(Booking.technician_id == f.technician_id)
        if f.search:
            term = f.search.strip()
            ref = _REF_RE.match(term)
            pattern = f"%{term}%"
            conditions = [
                Booking.customer.has(or_(User.full_name.ilike(pattern), User.email.ilike(pattern))),
                Booking.service.has(Service.name.ilike(pattern)),
            ]
            if ref:
                conditions.append(Booking.id == int(ref.group(1)))
            stmt = stmt.where(or_(*conditions))
        return stmt
