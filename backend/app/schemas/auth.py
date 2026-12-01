from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.user import FullName, Password, Phone, UserRead, normalize_email


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: FullName
    phone: Phone | None = None
    password: Password

    _normalize_email = field_validator("email", mode="after")(normalize_email)

    @field_validator("phone", mode="before")
    @classmethod
    def _blank_phone_to_none(cls, value: str | None) -> str | None:
        return value.strip() or None if isinstance(value, str) else value

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "email": "new.customer@example.com",
                    "full_name": "Sita Gurung",
                    "phone": "9801112233",
                    "password": "a-strong-password",
                }
            ]
        }
    }


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    _normalize_email = field_validator("email", mode="after")(normalize_email)

    model_config = {
        "json_schema_extra": {
            "examples": [{"email": "aarati@example.com", "password": "Customer@1234"}]
        }
    }


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Access token lifetime in seconds")


class AuthResponse(TokenResponse):
    user: UserRead
