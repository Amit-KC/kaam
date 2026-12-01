from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, computed_field

from app.models.enums import BookingStatus, UserRole
from app.schemas.catalog import AreaRead, CategoryBrief, Money
from app.schemas.common import LocalDatetime, ORMModel


def format_booking_ref(booking_id: int) -> str:
    return f"BK-{booking_id:04d}"


# ---- nested briefs -----------------------------------------------------------


class ServiceBrief(ORMModel):
    id: int
    name: str
    slug: str
    duration_minutes: int
    category: CategoryBrief


class TechnicianBrief(ORMModel):
    id: int
    full_name: str
    phone: str | None


class CustomerBrief(ORMModel):
    id: int
    full_name: str
    email: str
    phone: str | None


class ActorBrief(ORMModel):
    id: int
    full_name: str
    role: UserRole


class StatusHistoryRead(ORMModel):
    from_status: BookingStatus | None
    to_status: BookingStatus
    note: str | None
    created_at: LocalDatetime
    changed_by: ActorBrief | None


# ---- bookings ----------------------------------------------------------------


class BookingRead(ORMModel):
    id: int
    status: BookingStatus
    scheduled_start: LocalDatetime
    scheduled_end: LocalDatetime
    price: Money
    address_line: str
    notes: str | None
    status_changed_at: LocalDatetime
    created_at: LocalDatetime
    updated_at: LocalDatetime
    service: ServiceBrief
    area: AreaRead
    technician: TechnicianBrief

    @computed_field  # type: ignore[prop-decorator]
    @property
    def reference(self) -> str:
        return format_booking_ref(self.id)


class BookingAdminListItem(BookingRead):
    customer: CustomerBrief


class BookingPermissions(BaseModel):
    allowed_transitions: list[BookingStatus] = Field(
        description="Statuses the current user may move this booking to"
    )
    can_cancel: bool
    cancel_blocked_reason: str | None = None


class BookingDetail(BookingAdminListItem):
    status_history: list[StatusHistoryRead]
    permissions: BookingPermissions


Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=255)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class BookingCreate(BaseModel):
    service_id: int = Field(gt=0)
    scheduled_start: AwareDatetime = Field(
        description="Slot start with timezone offset, e.g. 2026-12-03T10:00:00+05:45"
    )
    area_id: int = Field(gt=0)
    address_line: Address
    notes: Notes | None = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "service_id": 1,
                    "scheduled_start": "2026-12-03T10:00:00+05:45",
                    "area_id": 1,
                    "address_line": "House 12, Shantinagar Marg",
                    "notes": "The leak is under the sink, gate code 4412",
                }
            ]
        }
    }


class BookingCancel(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None


class BookingStatusUpdate(BaseModel):
    status: BookingStatus
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    expected_status: BookingStatus | None = Field(
        default=None,
        description="Optimistic check: reject with 409 if the booking's status has changed since "
        "the client last saw it.",
    )


BookingScope = Literal["upcoming", "past", "cancelled", "all"]


class CustomerBookingSummary(BaseModel):
    upcoming: int
    past: int
    cancelled: int
    next_booking: BookingRead | None


class StatusCounts(BaseModel):
    PENDING: int = 0
    CONFIRMED: int = 0
    IN_PROGRESS: int = 0
    COMPLETED: int = 0
    CANCELLED: int = 0
    total: int = 0


# ---- availability ------------------------------------------------------------


class SlotRead(BaseModel):
    start: LocalDatetime
    end: LocalDatetime
    label: str = Field(description="Local start time, e.g. 10:00")
    available: bool
    reason: Literal["past", "full"] | None = None


class DaySlots(BaseModel):
    date: date
    service_id: int
    duration_minutes: int
    timezone: str
    slots: list[SlotRead]
