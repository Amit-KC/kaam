"""Shared fixtures.

Integration tests run against a dedicated Postgres database (``kaam_test`` by default) that is
dropped, recreated, and migrated with Alembic once per session, then truncated and loaded with a
small baseline before each test. Redis uses its own logical database (15) and is flushed per test.

The business clock (``now_local``) is frozen per test so slot rules don't depend on when the
suite runs.
"""

import asyncio
import contextlib
import os
import subprocess
import sys
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://kaam:kaam@localhost:5433/kaam_test"
)
os.environ.update(
    DATABASE_URL=TEST_DATABASE_URL,
    REDIS_URL=os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15"),
    ENVIRONMENT="test",
    SEED_DEMO_DATA="false",
    LOG_LEVEL="WARNING",
    JWT_SECRET_KEY="test-secret-key-that-is-at-least-32-bytes",
)

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.cache import cache  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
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
from app.services import availability_service, booking_service  # noqa: E402
from app.services.availability_service import TZ  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent
API = "/api/v1"
PASSWORD = "Secret@1234"

# Tuesday 1 Dec 2026, 08:00 in Kathmandu: before the working day starts.
FROZEN_NOW = datetime(2026, 12, 1, 8, 0, tzinfo=TZ)
TODAY = FROZEN_NOW.date()


def local(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), TZ)


def iso(day: date, hour: int, minute: int = 0) -> str:
    return local(day, hour, minute).isoformat()


# ---- database lifecycle -------------------------------------------------------------------


async def _recreate_database() -> None:
    parts = urlsplit(TEST_DATABASE_URL.replace("+asyncpg", ""))
    db_name = parts.path.lstrip("/")
    admin_dsn = urlunsplit(parts._replace(path="/postgres"))
    conn = await asyncpg.connect(admin_dsn)
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{db_name}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session")
def migrated_database() -> None:
    db_name = urlsplit(TEST_DATABASE_URL).path.lstrip("/")
    if not db_name.endswith("_test"):
        pytest.exit(f"Refusing to drop {db_name!r}: test database names must end in _test")
    # Runs outside the test event loop: asyncio.run in a worker thread, Alembic in a subprocess.
    try:
        with ThreadPoolExecutor(1) as pool:
            pool.submit(asyncio.run, _recreate_database()).result()
    except (OSError, asyncpg.PostgresError) as exc:
        pytest.exit(f"Test database unavailable at {TEST_DATABASE_URL}: {exc}", returncode=1)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=os.environ.copy(),
        check=True,
        capture_output=True,
    )


@pytest.fixture(scope="session")
def password_hash() -> str:
    return hash_password(PASSWORD)


# ---- baseline data ------------------------------------------------------------------------


@dataclass
class Baseline:
    admin: User
    aarati: User
    bikash: User
    disabled: User
    plumbing: Category
    electrical: Category
    painting: Category
    baneshwor: Area
    thamel: Area
    sink: Service  # plumbing, 60 min, two plumbers
    geyser: Service  # plumbing, 90 min
    fan: Service  # electrical, 60 min, one electrician
    painting_job: Service  # painting, 240 min, one painter
    retired: Service  # inactive
    plumbers: list[Technician]
    electrician: Technician
    painter: Technician


async def _load_baseline(password_hash: str) -> Baseline:
    async with SessionLocal() as s:
        tables = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
        await s.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))

        plumbing = Category(name="Plumbing", slug="plumbing", icon="Wrench", sort_order=0)
        electrical = Category(name="Electrical", slug="electrical", icon="Zap", sort_order=1)
        painting = Category(name="Painting", slug="painting", icon="PaintRoller", sort_order=2)
        baneshwor = Area(name="Baneshwor", slug="baneshwor", sort_order=0)
        thamel = Area(name="Thamel", slug="thamel", sort_order=1)
        s.add_all([plumbing, electrical, painting, baneshwor, thamel])
        await s.flush()

        def service(cat: Category, name: str, price: int, minutes: int, active: bool = True):
            return Service(
                category=cat,
                name=name,
                slug=name.lower().replace(" ", "-"),
                description=f"{name} description",
                included=["Inspection", "Repair"],
                price=Decimal(price),
                duration_minutes=minutes,
                is_active=active,
            )

        sink = service(plumbing, "Kitchen sink repair", 1800, 60)
        geyser = service(plumbing, "Geyser servicing", 2500, 90)
        fan = service(electrical, "Ceiling fan installation", 1500, 60)
        painting_job = service(painting, "Room painting", 6000, 240)
        retired = service(plumbing, "Old pipe service", 900, 60, active=False)

        plumbers = [
            Technician(full_name="Ram Plumber", phone="9800000001", skills=[plumbing]),
            Technician(full_name="Hari Plumber", phone="9800000002", skills=[plumbing]),
        ]
        electrician = Technician(full_name="Sita Electric", phone="9800000003", skills=[electrical])
        painter = Technician(full_name="Gita Painter", phone="9800000004", skills=[painting])

        def user(email: str, name: str, role=UserRole.CUSTOMER, active: bool = True) -> User:
            return User(
                email=email,
                full_name=name,
                password_hash=password_hash,
                role=role,
                is_active=active,
            )

        admin = user("admin@kaam.np", "Kaam Admin", UserRole.ADMIN)
        aarati = user("aarati@example.com", "Aarati Shrestha")
        bikash = user("bikash@example.com", "Bikash Thapa")
        disabled = user("disabled@example.com", "Disabled User", active=False)

        s.add_all(
            [sink, geyser, fan, painting_job, retired, *plumbers, electrician, painter]
            + [admin, aarati, bikash, disabled]
        )
        await s.commit()

        return Baseline(
            admin=admin,
            aarati=aarati,
            bikash=bikash,
            disabled=disabled,
            plumbing=plumbing,
            electrical=electrical,
            painting=painting,
            baneshwor=baneshwor,
            thamel=thamel,
            sink=sink,
            geyser=geyser,
            fan=fan,
            painting_job=painting_job,
            retired=retired,
            plumbers=plumbers,
            electrician=electrician,
            painter=painter,
        )


@pytest.fixture
async def data(migrated_database: None, password_hash: str) -> AsyncIterator[Baseline]:
    cache._skip_until = 0.0
    if cache.enabled:
        with contextlib.suppress(Exception):  # Redis down: the cache bypasses itself
            await cache._redis.flushdb()  # type: ignore[union-attr]
    yield await _load_baseline(password_hash)


# ---- clock --------------------------------------------------------------------------------


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def set(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    frozen = Clock(FROZEN_NOW)
    monkeypatch.setattr(availability_service, "now_local", frozen)
    monkeypatch.setattr(booking_service, "now_local", frozen)
    return frozen


# ---- HTTP ---------------------------------------------------------------------------------


@pytest.fixture
async def client(data: Baseline) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def make_client(data: Baseline) -> AsyncIterator[Callable[[], AsyncClient]]:
    """Extra independent clients (own cookie jars) for multi-user tests."""
    clients: list[AsyncClient] = []

    def factory() -> AsyncClient:
        c = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        clients.append(c)
        return c

    yield factory
    for c in clients:
        await c.aclose()


def auth(user: User) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.role.value)
    return {"Authorization": f"Bearer {token}"}


# ---- helpers ------------------------------------------------------------------------------


async def create_customer(email: str, password_hash: str, name: str = "Test Customer") -> User:
    async with SessionLocal() as s:
        user = User(email=email, full_name=name, password_hash=password_hash)
        s.add(user)
        await s.commit()
        return user


async def insert_booking(
    *,
    customer: User,
    service: Service,
    technician: Technician,
    area: Area,
    start: datetime,
    status: BookingStatus = BookingStatus.PENDING,
) -> Booking:
    """Insert a booking directly, bypassing slot validation (for arranging state)."""
    async with SessionLocal() as s:
        booking = Booking(
            customer_id=customer.id,
            service_id=service.id,
            technician_id=technician.id,
            area_id=area.id,
            address_line="House 1, Test Marg",
            scheduled_start=start,
            scheduled_end=start + timedelta(minutes=service.duration_minutes),
            status=status,
            price=service.price,
        )
        booking.status_history = [BookingStatusHistory(from_status=None, to_status=status)]
        s.add(booking)
        await s.commit()
        return booking


def booking_payload(
    service: Service, area: Area, start: datetime | str, **extra: Any
) -> dict[str, Any]:
    return {
        "service_id": service.id,
        "area_id": area.id,
        "scheduled_start": start if isinstance(start, str) else start.isoformat(),
        "address_line": "House 12, Shantinagar Marg",
        **extra,
    }


def error_code(response: Any) -> str:
    return response.json()["error"]["code"]
