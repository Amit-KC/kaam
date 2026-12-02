"""Seed demo data.

Usage:
    python -m app.db.seed                      # seeds only if the database has no users
    python -m app.db.seed --reset              # wipes all data, then seeds
    python -m app.db.seed --refresh-if-stale   # reseeds once no booking is scheduled past tomorrow

Bookings are generated relative to the day of seeding, so a long-running demo deployment slowly
turns into all-past data. `--refresh-if-stale` (SEED_DEMO_DATA=refresh) wipes and reseeds in that
case only. It's meant for demo deployments: it would also wipe real data with no future bookings.
"""

import argparse
import asyncio
import logging
import math
import random
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import configure_logging
from app.core.security import hash_password
from app.db import seed_data as data
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import (
    Area,
    Booking,
    BookingStatus,
    BookingStatusHistory,
    Category,
    Service,
    Technician,
    User,
    UserRole,
)

logger = logging.getLogger("app.seed")

TZ = ZoneInfo(settings.timezone)
RNG_SEED = 20261201


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


@dataclass
class Interval:
    start: datetime
    end: datetime

    def overlaps(self, other: "Interval") -> bool:
        return self.start < other.end and other.start < self.end


class Schedule:
    """In-memory occupancy so generated bookings respect the no-overlap constraint."""

    def __init__(self) -> None:
        self._busy: dict[tuple[str, int], list[Interval]] = {}

    def is_free(self, key: tuple[str, int], slot: Interval) -> bool:
        return not any(slot.overlaps(b) for b in self._busy.get(key, []))

    def occupy(self, key: tuple[str, int], slot: Interval) -> None:
        self._busy.setdefault(key, []).append(slot)


async def reset_database(session: AsyncSession) -> None:
    tables = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
    await session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    await session.commit()
    logger.info("Database wiped")


async def seed(session: AsyncSession) -> bool:
    if await session.scalar(select(func.count()).select_from(User)):
        logger.info("Database already has users, skipping seed")
        return False

    rng = random.Random(RNG_SEED)

    # Reference data is flushed before anything links to it, so ids follow the listed order.
    categories = {
        slug: Category(name=name, slug=slug, icon=icon, sort_order=i)
        for i, (name, slug, icon) in enumerate(data.CATEGORIES)
    }
    for category in categories.values():
        session.add(category)
        await session.flush()
    areas = [Area(name=name, slug=slugify(name), sort_order=i) for i, name in enumerate(data.AREAS)]
    session.add_all(areas)
    await session.flush()

    services = [
        Service(
            category=categories[s["category"]],
            name=s["name"],
            slug=slugify(s["name"]),
            description=s["description"],
            included=s["included"],
            price=Decimal(s["price"]),
            duration_minutes=s["duration"],
        )
        for s in data.SERVICES
    ]
    technicians = [
        Technician(full_name=name, phone=phone, skills=[categories[c] for c in skills])
        for name, phone, skills in data.TECHNICIANS
    ]
    admin = User(
        email=data.ADMIN["email"],
        full_name=data.ADMIN["full_name"],
        phone=data.ADMIN["phone"],
        password_hash=hash_password(data.ADMIN["password"]),
        role=UserRole.ADMIN,
    )
    customer_hash = hash_password(data.CUSTOMER_PASSWORD)
    customers = [
        User(**c, password_hash=customer_hash, role=UserRole.CUSTOMER) for c in data.CUSTOMERS
    ]

    session.add_all([*services, *technicians, admin, *customers])
    await session.flush()

    bookings = _generate_bookings(rng, services, technicians, areas, customers, admin)
    session.add_all(bookings)
    await session.commit()

    logger.info(
        "Seeded %d categories, %d areas, %d services, %d technicians, %d users, %d bookings",
        len(categories),
        len(areas),
        len(services),
        len(technicians),
        len(customers) + 1,
        len(bookings),
    )
    return True


def _generate_bookings(
    rng: random.Random,
    services: list[Service],
    technicians: list[Technician],
    areas: list[Area],
    customers: list[User],
    admin: User,
) -> list[Booking]:
    now = datetime.now(TZ).replace(second=0, microsecond=0)
    today = now.date()
    schedule = Schedule()
    techs_by_category: dict[int, list[Technician]] = {}
    for t in technicians:
        for c in t.skills:
            techs_by_category.setdefault(c.id, []).append(t)
    by_name = {s.name: s for s in services}
    area_by_name = {a.name: a for a in areas}
    aarati = customers[0]

    bookings: list[Booking] = []

    def try_book(
        customer: User,
        service: Service,
        day: date,
        hour: int,
        area: Area,
        status: BookingStatus | None = None,
        notes: str | None = None,
    ) -> Booking | None:
        start = datetime.combine(day, time(hour), TZ)
        slot = Interval(start, start + timedelta(minutes=service.duration_minutes))
        if not schedule.is_free(("customer", customer.id), slot):
            return None
        candidates = techs_by_category.get(service.category_id, [])[:]
        rng.shuffle(candidates)
        tech = next((t for t in candidates if schedule.is_free(("tech", t.id), slot)), None)
        if tech is None:
            return None

        status = status or _pick_status(rng, slot, now)
        booking = Booking(
            customer_id=customer.id,
            service_id=service.id,
            technician_id=tech.id,
            area_id=area.id,
            address_line=f"House {rng.randint(3, 180)}, {rng.choice(data.STREETS[area.name])}",
            notes=notes if notes is not None else _maybe(rng, data.NOTES, 0.4),
            scheduled_start=slot.start,
            scheduled_end=slot.end,
            status=status,
            price=service.price,
        )
        _attach_history(rng, booking, slot, now, customer, admin)
        if status != BookingStatus.CANCELLED:
            schedule.occupy(("tech", tech.id), slot)
            schedule.occupy(("customer", customer.id), slot)
        bookings.append(booking)
        return booking

    # Hand-placed bookings so the demo customer has a clear story.
    baneshwor = area_by_name["Baneshwor"]
    try_book(
        aarati,
        by_name["Kitchen sink leak repair"],
        today + timedelta(days=2),
        10,
        baneshwor,
        BookingStatus.CONFIRMED,
        data.NOTES[0],
    )
    try_book(
        aarati,
        by_name["Geyser servicing"],
        today + timedelta(days=5),
        14,
        baneshwor,
        BookingStatus.PENDING,
    )
    for offset, name in [
        (-4, "Split AC servicing"),
        (-11, "Ceiling fan installation"),
        (-18, "Door lock and hinge repair"),
        (-25, "Inverter battery check"),
    ]:
        try_book(
            aarati,
            by_name[name],
            today + timedelta(days=offset),
            11,
            baneshwor,
            BookingStatus.COMPLETED,
        )
    try_book(
        aarati,
        by_name["Bathroom tap replacement"],
        today - timedelta(days=8),
        15,
        baneshwor,
        BookingStatus.CANCELLED,
    )

    # Random fill across the past three weeks and the next ten days.
    for offset in range(-21, 11):
        day = today + timedelta(days=offset)
        per_day = rng.randint(3, 6) if abs(offset) <= 1 else rng.randint(1, 3)
        for _ in range(per_day):
            service = rng.choice(services)
            last_start = settings.work_day_end_hour - math.ceil(service.duration_minutes / 60)
            hour = rng.randint(settings.work_day_start_hour, last_start)
            try_book(rng.choice(customers[1:]), service, day, hour, rng.choice(areas))

    return bookings


def _pick_status(rng: random.Random, slot: Interval, now: datetime) -> BookingStatus:
    if slot.end <= now:
        return BookingStatus.CANCELLED if rng.random() < 0.15 else BookingStatus.COMPLETED
    if slot.start <= now:
        return BookingStatus.IN_PROGRESS
    if slot.start.date() == now.date():
        return BookingStatus.CONFIRMED
    roll = rng.random()
    if roll < 0.1:
        return BookingStatus.CANCELLED
    if (slot.start - now).days >= 5:
        return BookingStatus.PENDING if roll < 0.75 else BookingStatus.CONFIRMED
    return BookingStatus.PENDING if roll < 0.45 else BookingStatus.CONFIRMED


def _attach_history(
    rng: random.Random,
    booking: Booking,
    slot: Interval,
    now: datetime,
    customer: User,
    admin: User,
) -> None:
    created = slot.start - timedelta(days=rng.randint(1, 6), hours=rng.randint(0, 8))
    if created >= now:
        created = now - timedelta(hours=rng.randint(1, 20))

    def at(moment: datetime) -> datetime:
        return min(moment, now)

    steps: list[tuple[BookingStatus | None, BookingStatus, datetime, User]] = [
        (None, BookingStatus.PENDING, created, customer)
    ]
    target = booking.status
    confirmed_at = at(created + timedelta(hours=rng.randint(1, 5)))

    if target == BookingStatus.CANCELLED:
        if rng.random() < 0.5:
            steps.append((BookingStatus.PENDING, BookingStatus.CONFIRMED, confirmed_at, admin))
        prev = steps[-1][1]
        cancel_at = at(steps[-1][2] + timedelta(hours=rng.randint(1, 12)))
        cancel_at = min(cancel_at, slot.start - timedelta(minutes=30))
        cancel_at = at(max(cancel_at, steps[-1][2] + timedelta(minutes=5)))
        steps.append((prev, BookingStatus.CANCELLED, cancel_at, rng.choice([customer, admin])))
    else:
        forward = [
            (BookingStatus.CONFIRMED, confirmed_at),
            (BookingStatus.IN_PROGRESS, slot.start),
            (BookingStatus.COMPLETED, slot.end),
        ]
        reached = [s for s, _ in forward]
        if target in reached:
            for status, moment in forward[: reached.index(target) + 1]:
                steps.append((steps[-1][1], status, at(moment), admin))

    booking.created_at = created
    booking.updated_at = steps[-1][2]
    booking.status_changed_at = steps[-1][2]
    booking.status_history = [
        BookingStatusHistory(from_status=frm, to_status=to, changed_by_id=who.id, created_at=moment)
        for frm, to, moment, who in steps
    ]


def _maybe(rng: random.Random, options: list[str], probability: float) -> str | None:
    return rng.choice(options) if rng.random() < probability else None


async def demo_is_stale(session: AsyncSession, now: datetime | None = None) -> bool:
    """True when nothing is booked after tomorrow, i.e. the demo data has aged into the past."""
    latest = await session.scalar(select(func.max(Booking.scheduled_start)))
    return latest is None or latest < (now or datetime.now(TZ)) + timedelta(days=1)


async def main(reset: bool, refresh_if_stale: bool = False) -> None:
    configure_logging()
    async with SessionLocal() as session:
        if refresh_if_stale and not reset and await demo_is_stale(session):
            logger.info("Demo bookings have aged out, reseeding")
            reset = True
        if reset:
            await reset_database(session)
        await seed(session)
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed demo data")
    parser.add_argument("--reset", action="store_true", help="wipe all data before seeding")
    parser.add_argument(
        "--refresh-if-stale",
        action="store_true",
        help="wipe and reseed only when no booking is scheduled after tomorrow",
    )
    args = parser.parse_args()
    asyncio.run(main(args.reset, args.refresh_if_stale))
