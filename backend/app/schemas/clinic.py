import re
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from pycountry import currencies


def validate_currency(value: str) -> str:
    if not re.fullmatch(r"[A-Z]{3}", value) or currencies.get(alpha_3=value) is None:
        raise ValueError("Use an ISO 4217 currency code")
    return value


def validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Use an IANA time zone name") from None
    return value


class ClinicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str | None
    phone_e164: str | None
    address: str | None
    timezone: str
    currency: str


class ClinicUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None
    phone_e164: str | None = Field(default=None, pattern=r"^[+][1-9][0-9]{1,14}$")
    address: str | None = Field(default=None, max_length=500)
    timezone: str | None = Field(default=None, max_length=80)
    currency: str | None = None

    @field_validator("name", "timezone", "currency")
    @classmethod
    def reject_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("This field cannot be null")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        return value.lower() if value is not None else None

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        return validate_timezone(value)

    @field_validator("currency")
    @classmethod
    def check_currency(cls, value: str) -> str:
        return validate_currency(value)
