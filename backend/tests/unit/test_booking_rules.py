from itertools import product

import pytest

from app.core.exceptions import BusinessRuleError
from app.domain.booking_rules import (
    allowed_transitions,
    can_transition,
    customer_cancel_blocked_reason,
    ensure_transition,
)
from app.models import BookingStatus as S

VALID = {
    (S.PENDING, S.CONFIRMED),
    (S.PENDING, S.CANCELLED),
    (S.CONFIRMED, S.IN_PROGRESS),
    (S.CONFIRMED, S.CANCELLED),
    (S.IN_PROGRESS, S.COMPLETED),
}


@pytest.mark.parametrize(("current", "target"), list(product(S, S)))
def test_transition_matrix(current: S, target: S) -> None:
    expected = (current, target) in VALID
    assert can_transition(current, target) is expected
    if expected:
        ensure_transition(current, target)
    else:
        with pytest.raises(BusinessRuleError) as exc:
            ensure_transition(current, target)
        assert exc.value.code == "invalid_transition"
        assert exc.value.details["allowed"] == allowed_transitions(current)


@pytest.mark.parametrize("terminal", [S.COMPLETED, S.CANCELLED])
def test_terminal_statuses_have_no_moves(terminal: S) -> None:
    assert allowed_transitions(terminal) == []


def test_allowed_transitions_put_cancel_last() -> None:
    assert allowed_transitions(S.PENDING) == [S.CONFIRMED, S.CANCELLED]
    assert allowed_transitions(S.CONFIRMED) == [S.IN_PROGRESS, S.CANCELLED]


def test_same_status_is_rejected_with_specific_message() -> None:
    with pytest.raises(BusinessRuleError, match="already confirmed"):
        ensure_transition(S.CONFIRMED, S.CONFIRMED)


@pytest.mark.parametrize(
    ("status", "blocked"),
    [
        (S.PENDING, False),
        (S.CONFIRMED, False),
        (S.IN_PROGRESS, True),
        (S.COMPLETED, True),
        (S.CANCELLED, True),
    ],
)
def test_customer_cancel_rules(status: S, blocked: bool) -> None:
    assert (customer_cancel_blocked_reason(status) is not None) is blocked
