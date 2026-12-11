from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .business_fields import BusinessText
from .pagination import PageQuery


class ContactCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    display_name: BusinessText | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None
    phone_e164: str | None = Field(default=None, pattern=r"^[+][1-9][0-9]{1,14}$")
    allow_shared_identity: bool = Field(default=False, strict=True)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email):
        return email.lower() if email else None


class ContactUpdate(ContactCreate):
    active: bool | None = Field(default=None, strict=True)

    @field_validator("active")
    @classmethod
    def check_active(cls, value):
        if value is None:
            raise ValueError("active must be a boolean")
        return value


class ContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str | None
    email: str | None
    phone_e164: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ContactFilters(PageQuery):
    q: BusinessText | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None
    phone_e164: str | None = Field(default=None, pattern=r"^[+][1-9][0-9]{1,14}$")
    status: Literal["active", "archived", "all"] = "active"
