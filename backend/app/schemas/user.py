import re
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, StringConstraints, field_validator

from app.models.enums import UserRole
from app.schemas.common import ORMModel

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]

# Nepali mobile (98XXXXXXXX / 97XXXXXXXX / 96XXXXXXXX) or landline with area code (01XXXXXXX).
_PHONE_RE = re.compile(r"^(9[678]\d{8}|0\d{7,9})$")


def _validate_phone(value: str) -> str:
    value = re.sub(r"[\s-]", "", value)
    if not _PHONE_RE.fullmatch(value):
        raise ValueError("Enter a mobile number like 9801234567 or a landline like 015550142")
    return value


Phone = Annotated[str, AfterValidator(_validate_phone)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


def normalize_email(value: str) -> str:
    return value.strip().lower()


class UserRead(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    phone: str | None
    role: UserRole
    is_active: bool
    created_at: datetime


class UserAdminRead(UserRead):
    booking_count: int = 0


class UserUpdate(ORMModel):
    full_name: FullName | None = None
    phone: Phone | None = None

    @field_validator("phone", mode="before")
    @classmethod
    def _blank_phone_to_none(cls, value: str | None) -> str | None:
        return value.strip() or None if isinstance(value, str) else value
