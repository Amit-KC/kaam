from datetime import UTC, timedelta

import pytest

from app.core.exceptions import InvalidInputError
from app.services.availability_service import (
    AvailabilityService,
    _Window,
    candidate_starts,
    last_bookable_day,
)
from tests.conftest import FROZEN_NOW, TODAY, Clock, local

TOMORROW = TODAY + timedelta(days=1)


def test_candidate_starts_fit_inside_working_day() -> None:
    hourly = candidate_starts(TOMORROW, 60)
    assert [s.hour for s in hourly] == list(range(9, 18))

    # A 4-hour job must finish by 18:00, so the last start is 14:00.
    long_job = candidate_starts(TOMORROW, 240)
    assert long_job[-1] == local(TOMORROW, 14)

    # 90 minutes: 16:00 would end at 17:30, 17:00 would overrun.
    assert candidate_starts(TOMORROW, 90)[-1] == local(TOMORROW, 16)


def test_candidate_starts_empty_when_job_longer_than_day() -> None:
    assert candidate_starts(TOMORROW, 10 * 60) == []


@pytest.fixture
def availability() -> AvailabilityService:
    return AvailabilityService(session=None)  # type: ignore[arg-type]  (validation is pure)


def test_validate_start_accepts_slot_and_normalises_timezone(
    availability: AvailabilityService,
) -> None:
    start_utc = local(TOMORROW, 10).astimezone(UTC)
    result = availability.validate_start(start_utc, 60)
    assert result == local(TOMORROW, 10)
    assert result.utcoffset() == timedelta(hours=5, minutes=45)


@pytest.mark.parametrize(
    ("start", "duration", "fragment"),
    [
        (local(TOMORROW, 10, 30), 60, "on the hour"),  # off-grid
        (local(TOMORROW, 8), 60, "on the hour"),  # before opening
        (local(TOMORROW, 17), 120, "on the hour"),  # would overrun 18:00
        (local(TODAY - timedelta(days=1), 10), 60, "too soon"),  # past
        (local(TODAY + timedelta(days=31), 10), 60, "30 days"),  # beyond horizon
    ],
)
def test_validate_start_rejects(
    availability: AvailabilityService, start, duration: int, fragment: str
) -> None:
    with pytest.raises(InvalidInputError, match=fragment) as exc:
        availability.validate_start(start, duration)
    assert exc.value.code == "invalid_slot"


def test_minimum_notice_is_enforced(availability: AvailabilityService, clock: Clock) -> None:
    clock.set(local(TOMORROW, 9, 30))
    with pytest.raises(InvalidInputError, match="too soon"):
        availability.validate_start(local(TOMORROW, 10), 60)  # 30 min away, notice is 60
    assert availability.validate_start(local(TOMORROW, 11), 60) == local(TOMORROW, 11)


def test_horizon_last_day_is_bookable(availability: AvailabilityService) -> None:
    last = last_bookable_day(FROZEN_NOW)
    assert last == TODAY + timedelta(days=30)
    assert availability.validate_start(local(last, 9), 60) == local(last, 9)


def test_validate_day_bounds(availability: AvailabilityService) -> None:
    availability.validate_day(TODAY)
    availability.validate_day(TODAY + timedelta(days=30))
    for bad in (TODAY - timedelta(days=1), TODAY + timedelta(days=31)):
        with pytest.raises(InvalidInputError) as exc:
            availability.validate_day(bad)
        assert exc.value.code == "invalid_date"


def test_window_free_techs_treats_touching_intervals_as_free() -> None:
    busy_start, busy_end = local(TOMORROW, 10), local(TOMORROW, 11)
    window = _Window(techs_by_category={1: [7, 8]}, busy={7: [(busy_start, busy_end)]})
    assert window.free_techs(1, local(TOMORROW, 10), local(TOMORROW, 11)) == [8]
    assert window.free_techs(1, local(TOMORROW, 10, 30), local(TOMORROW, 11, 30)) == [8]
    # Back-to-back jobs don't overlap.
    assert window.free_techs(1, local(TOMORROW, 11), local(TOMORROW, 12)) == [7, 8]
    assert window.free_techs(1, local(TOMORROW, 9), local(TOMORROW, 10)) == [7, 8]
    assert window.free_techs(2, local(TOMORROW, 9), local(TOMORROW, 10)) == []
