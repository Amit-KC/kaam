import math
from datetime import datetime
from typing import Annotated, Any, Generic, TypeVar
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, PlainSerializer

from app.core.config import settings

T = TypeVar("T")

_TZ = ZoneInfo(settings.timezone)

# Datetimes are stored in UTC; API responses use the business timezone offset (+05:45) so
# clients read "10:00" bookings as 10:00 without guessing.
LocalDatetime = Annotated[
    datetime,
    PlainSerializer(lambda v: v.astimezone(_TZ).isoformat(), return_type=str, when_used="json"),
]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):  # noqa: UP046 (PEP 695 syntax needs Python 3.12)
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int

    @classmethod
    def build(cls, items: list[T], total: int, page: int, page_size: int) -> "Page[T]":
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=math.ceil(total / page_size) if total else 0,
        )


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


def error_responses(*codes: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI `responses=` helper so documented errors share one schema."""
    descriptions = {
        400: "Bad request",
        401: "Not authenticated or token invalid/expired",
        403: "Authenticated but not allowed",
        404: "Not found",
        409: "Conflict with current state",
        422: "Validation error or business rule violation",
        429: "Too many attempts; retry after the Retry-After seconds",
    }
    return {c: {"model": ErrorResponse, "description": descriptions.get(c, "Error")} for c in codes}
