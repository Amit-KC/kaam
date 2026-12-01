"""Booking notifications, run as FastAPI background tasks after the response is sent.

This is a stub transport (structured log line). Swapping in email/SMS or a queue worker
(e.g. arq/Celery on Redis) only changes `_deliver`.
"""

import logging

from app.models import BookingStatus

logger = logging.getLogger("app.notifications")

_TEMPLATES = {
    "created": "Booking {ref} requested for {when}. We'll confirm it shortly.",
    BookingStatus.CONFIRMED: "Booking {ref} is confirmed for {when}.",
    BookingStatus.IN_PROGRESS: "Your technician has started job {ref}.",
    BookingStatus.COMPLETED: "Job {ref} is complete. Thanks for using Kaam.",
    BookingStatus.CANCELLED: "Booking {ref} for {when} was cancelled.",
}


async def notify_customer(*, email: str, ref: str, when: str, event: str | BookingStatus) -> None:
    template = _TEMPLATES.get(event)
    if template is None:
        return
    await _deliver(email, template.format(ref=ref, when=when))


async def _deliver(recipient: str, message: str) -> None:
    logger.info("notify to=%s message=%r", _mask(recipient), message)


def _mask(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"
