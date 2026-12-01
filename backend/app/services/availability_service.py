"""Technician-based availability.

A slot is bookable when at least one active technician skilled in the service's category has no
active booking overlapping [start, start + duration). Data for a whole window is loaded in two
queries (skilled technicians, their active bookings) and slots are computed in memory.

The database exclusion constraint remains the final guard against races; this module decides
what to *offer*.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import InvalidInputError
from app.models import ACTIVE_BOOKING_STATUSES, Booking, Technician, technician_skills

TZ = ZoneInfo(settings.timezone)

Interval = tuple[datetime, datetime]


@dataclass(frozen=True)
class ServiceSpec:
    id: int
    category_id: int
    duration_minutes: int


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime
    available: bool
    reason: str | None  # "past" | "full"


@dataclass
class _Window:
    techs_by_category: dict[int, list[int]]
    busy: dict[int, list[Interval]]

    def free_techs(self, category_id: int, start: datetime, end: datetime) -> list[int]:
        return [
            t
            for t in self.techs_by_category.get(category_id, [])
            if not any(start < b_end and b_start < end for b_start, b_end in self.busy.get(t, []))
        ]

    def load_on(self, tech_id: int, day: date) -> int:
        return sum(1 for s, _ in self.busy.get(tech_id, []) if s.astimezone(TZ).date() == day)


def now_local() -> datetime:
    return datetime.now(TZ)


def day_bounds(day: date) -> Interval:
    start = datetime.combine(day, time.min, TZ)
    return start, start + timedelta(days=1)


def candidate_starts(day: date, duration_minutes: int) -> list[datetime]:
    first = datetime.combine(day, time(settings.work_day_start_hour), TZ)
    day_end = datetime.combine(day, time(settings.work_day_end_hour), TZ)
    last = day_end - timedelta(minutes=duration_minutes)
    step = timedelta(minutes=settings.slot_interval_minutes)
    starts, current = [], first
    while current <= last:
        starts.append(current)
        current += step
    return starts


def earliest_start(now: datetime | None = None) -> datetime:
    return (now or now_local()) + timedelta(minutes=settings.booking_min_notice_minutes)


def last_bookable_day(now: datetime | None = None) -> date:
    return (now or now_local()).date() + timedelta(days=settings.booking_horizon_days)


class AvailabilityService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---- validation --------------------------------------------------------

    def validate_start(self, start: datetime, duration_minutes: int) -> datetime:
        """Return the start in local time, or raise 422 invalid_slot with a specific reason."""
        local = start.astimezone(TZ)
        now = now_local()

        def fail(message: str) -> InvalidInputError:
            return InvalidInputError(
                message,
                code="invalid_slot",
                details=[{"field": "scheduled_start", "message": message}],
            )

        if local not in candidate_starts(local.date(), duration_minutes):
            raise fail(
                f"Pick a start time on the hour between {settings.work_day_start_hour:02d}:00 "
                f"and the end of the working day ({settings.work_day_end_hour:02d}:00)."
            )
        if local < earliest_start(now):
            raise fail("That time has passed or is too soon. Pick a later slot.")
        if local.date() > last_bookable_day(now):
            raise fail(f"Bookings open {settings.booking_horizon_days} days ahead.")
        return local

    def validate_day(self, day: date) -> None:
        today = now_local().date()
        if day < today or day > last_bookable_day():
            raise InvalidInputError(
                f"Pick a date between today and {settings.booking_horizon_days} days from now.",
                code="invalid_date",
                details=[{"field": "query.date", "message": "Date out of range"}],
            )

    # ---- queries -----------------------------------------------------------

    async def day_slots(self, service: ServiceSpec, day: date) -> list[Slot]:
        start, end = day_bounds(day)
        window = await self._load({service.category_id}, start, end)
        cutoff = earliest_start()
        slots = []
        for slot_start in candidate_starts(day, service.duration_minutes):
            slot_end = slot_start + timedelta(minutes=service.duration_minutes)
            if slot_start < cutoff:
                slots.append(Slot(slot_start, slot_end, False, "past"))
            elif window.free_techs(service.category_id, slot_start, slot_end):
                slots.append(Slot(slot_start, slot_end, True, None))
            else:
                slots.append(Slot(slot_start, slot_end, False, "full"))
        return slots

    async def next_available(self, service: ServiceSpec) -> datetime | None:
        now = now_local()
        first_day, last_day = now.date(), last_bookable_day(now)
        window = await self._load(
            {service.category_id}, day_bounds(first_day)[0], day_bounds(last_day)[1]
        )
        cutoff = earliest_start(now)
        day = first_day
        while day <= last_day:
            for slot_start in candidate_starts(day, service.duration_minutes):
                if slot_start < cutoff:
                    continue
                slot_end = slot_start + timedelta(minutes=service.duration_minutes)
                if window.free_techs(service.category_id, slot_start, slot_end):
                    return slot_start
            day += timedelta(days=1)
        return None

    async def free_technicians(self, service: ServiceSpec, start: datetime) -> list[int]:
        """Free, skilled technicians for this slot, least busy that day first."""
        day = start.astimezone(TZ).date()
        window = await self._load({service.category_id}, *day_bounds(day))
        end = start + timedelta(minutes=service.duration_minutes)
        free = window.free_techs(service.category_id, start, end)
        return sorted(free, key=lambda t: (window.load_on(t, day), t))

    async def services_available_today(self, services: Iterable[ServiceSpec]) -> set[int]:
        services = list(services)
        if not services:
            return set()
        today = now_local().date()
        window = await self._load({s.category_id for s in services}, *day_bounds(today))
        cutoff = earliest_start()
        available = set()
        for s in services:
            for slot_start in candidate_starts(today, s.duration_minutes):
                if slot_start < cutoff:
                    continue
                if window.free_techs(
                    s.category_id, slot_start, slot_start + timedelta(minutes=s.duration_minutes)
                ):
                    available.add(s.id)
                    break
        return available

    # ---- loading -----------------------------------------------------------

    async def _load(self, category_ids: set[int], start: datetime, end: datetime) -> _Window:
        skill_rows = await self.session.execute(
            select(technician_skills.c.category_id, Technician.id)
            .join(Technician, Technician.id == technician_skills.c.technician_id)
            .where(
                Technician.is_active.is_(True),
                technician_skills.c.category_id.in_(category_ids),
            )
            .order_by(Technician.id)
        )
        techs_by_category: dict[int, list[int]] = defaultdict(list)
        tech_ids: set[int] = set()
        for category_id, tech_id in skill_rows:
            techs_by_category[category_id].append(tech_id)
            tech_ids.add(tech_id)

        busy: dict[int, list[Interval]] = defaultdict(list)
        if tech_ids:
            booking_rows = await self.session.execute(
                select(Booking.technician_id, Booking.scheduled_start, Booking.scheduled_end).where(
                    Booking.technician_id.in_(tech_ids),
                    Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                    Booking.scheduled_start < end,
                    Booking.scheduled_end > start,
                )
            )
            for tech_id, b_start, b_end in booking_rows:
                busy[tech_id].append((b_start, b_end))
        return _Window(dict(techs_by_category), dict(busy))
