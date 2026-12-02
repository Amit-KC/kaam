from datetime import timedelta

from app.db.seed import demo_is_stale
from app.db.session import SessionLocal
from tests.conftest import FROZEN_NOW, TODAY, Baseline, insert_booking, local


async def test_no_bookings_counts_as_stale(data: Baseline) -> None:
    async with SessionLocal() as s:
        assert await demo_is_stale(s, now=FROZEN_NOW)


async def test_upcoming_bookings_keep_the_demo_fresh(data: Baseline) -> None:
    await insert_booking(
        customer=data.aarati, service=data.sink, technician=data.plumbers[0],
        area=data.baneshwor, start=local(TODAY + timedelta(days=5), 10),
    )  # fmt: skip
    async with SessionLocal() as s:
        assert not await demo_is_stale(s, now=FROZEN_NOW)
        # Ten days on, that booking is in the past and the demo needs reseeding.
        assert await demo_is_stale(s, now=FROZEN_NOW + timedelta(days=10))
