"""Booking status state machine: the single source of truth for allowed transitions."""

from app.core.exceptions import BusinessRuleError
from app.models.enums import BookingStatus

TRANSITIONS: dict[BookingStatus, frozenset[BookingStatus]] = {
    BookingStatus.PENDING: frozenset({BookingStatus.CONFIRMED, BookingStatus.CANCELLED}),
    BookingStatus.CONFIRMED: frozenset({BookingStatus.IN_PROGRESS, BookingStatus.CANCELLED}),
    BookingStatus.IN_PROGRESS: frozenset({BookingStatus.COMPLETED}),
    # Terminal. Reopening would need an explicit administrative process, which isn't offered.
    BookingStatus.COMPLETED: frozenset(),
    BookingStatus.CANCELLED: frozenset(),
}

# Customers may only cancel, and only before work starts.
CUSTOMER_CANCELLABLE: frozenset[BookingStatus] = frozenset(
    {BookingStatus.PENDING, BookingStatus.CONFIRMED}
)

# Display order for allowed actions: forward progress first, cancel last.
_ORDER = [
    BookingStatus.CONFIRMED,
    BookingStatus.IN_PROGRESS,
    BookingStatus.COMPLETED,
    BookingStatus.CANCELLED,
]


def allowed_transitions(current: BookingStatus) -> list[BookingStatus]:
    return [s for s in _ORDER if s in TRANSITIONS[current]]


def can_transition(current: BookingStatus, target: BookingStatus) -> bool:
    return target in TRANSITIONS[current]


def ensure_transition(current: BookingStatus, target: BookingStatus) -> None:
    if current == target:
        raise BusinessRuleError(
            f"This booking is already {_label(current)}.",
            code="invalid_transition",
            details={"from": current, "to": target, "allowed": allowed_transitions(current)},
        )
    if not can_transition(current, target):
        raise BusinessRuleError(
            f"A {_label(current)} booking can't be moved to {_label(target)}.",
            code="invalid_transition",
            details={"from": current, "to": target, "allowed": allowed_transitions(current)},
        )


def customer_cancel_blocked_reason(current: BookingStatus) -> str | None:
    if current in CUSTOMER_CANCELLABLE:
        return None
    if current == BookingStatus.IN_PROGRESS:
        return "Jobs already in progress can't be cancelled."
    if current == BookingStatus.COMPLETED:
        return "Completed jobs can't be cancelled."
    return "This booking is already cancelled."


def _label(status: BookingStatus) -> str:
    return status.value.replace("_", " ").lower()
