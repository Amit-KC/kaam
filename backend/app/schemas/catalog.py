from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    Field,
    PlainSerializer,
    StringConstraints,
    field_validator,
)

from app.core.config import settings
from app.schemas.common import LocalDatetime, ORMModel

Money = Annotated[
    Decimal,
    PlainSerializer(lambda v: float(v), return_type=float, when_used="json"),
]
ServiceName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
IncludedItem = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]

MIN_PRICE = Decimal("100")
MAX_PRICE = Decimal("1000000")


class CategoryBrief(ORMModel):
    id: int
    name: str
    slug: str
    icon: str


class CategoryRead(CategoryBrief):
    service_count: int = Field(description="Number of active services in this category")


class AreaRead(ORMModel):
    id: int
    name: str
    slug: str


class ServiceListItem(ORMModel):
    id: int
    name: str
    slug: str
    price: Money
    duration_minutes: int
    is_active: bool
    category: CategoryBrief


class ServiceDetail(ServiceListItem):
    description: str
    included: list[str]


class ServicePublicDetail(ServiceDetail):
    next_available_at: LocalDatetime | None = Field(
        default=None, description="Earliest bookable slot start, computed live"
    )


class ServiceAdminRead(ServiceDetail):
    booking_count: int = 0
    created_at: LocalDatetime
    updated_at: LocalDatetime


def _clean_included(items: list[str] | None) -> list[str] | None:
    if items is None:
        return None
    return [i for i in (s.strip() for s in items) if i]


def _check_duration(minutes: int | None) -> int | None:
    if minutes is None:
        return None
    workday = (settings.work_day_end_hour - settings.work_day_start_hour) * 60
    if minutes % 15:
        raise ValueError("Duration must be a multiple of 15 minutes")
    if minutes > workday:
        raise ValueError(f"Duration can't be longer than the {workday // 60}-hour working day")
    return minutes


class ServiceCreate(BaseModel):
    name: ServiceName
    category_id: int = Field(gt=0)
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] = ""
    included: list[IncludedItem] = Field(default_factory=list, max_length=20)
    price: Decimal = Field(ge=MIN_PRICE, le=MAX_PRICE, decimal_places=2)
    duration_minutes: int = Field(ge=15)
    is_active: bool = True

    _clean = field_validator("included", mode="after")(_clean_included)
    _duration = field_validator("duration_minutes", mode="after")(_check_duration)

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "name": "Water tank cleaning",
                    "category_id": 1,
                    "description": "Drain, scrub, and disinfect one rooftop water tank.",
                    "included": ["Draining the tank", "Scrubbing and disinfecting", "Refill check"],
                    "price": 2000,
                    "duration_minutes": 120,
                    "is_active": True,
                }
            ]
        }
    }


class ServiceUpdate(BaseModel):
    name: ServiceName | None = None
    category_id: int | None = Field(default=None, gt=0)
    description: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] | None
    ) = None
    included: list[IncludedItem] | None = Field(default=None, max_length=20)
    price: Decimal | None = Field(default=None, ge=MIN_PRICE, le=MAX_PRICE, decimal_places=2)
    duration_minutes: int | None = Field(default=None, ge=15)
    is_active: bool | None = None

    _clean = field_validator("included", mode="after")(_clean_included)
    _duration = field_validator("duration_minutes", mode="after")(_check_duration)

    @field_validator("*", mode="before")
    @classmethod
    def _no_explicit_nulls(cls, value: object) -> object:
        # Fields are optional (omit to keep), but an explicit null is never a valid value.
        if value is None:
            raise ValueError("This field can't be null")
        return value
