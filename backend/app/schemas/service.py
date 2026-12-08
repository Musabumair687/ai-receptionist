from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    duration_minutes: int
    price_minor_units: int | None
    archived_at: datetime | None


class ServiceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int = Field(strict=True, gt=0, le=1440)
    price_minor_units: int | None = Field(default=None, strict=True, ge=0, le=9007199254740991)


class ServiceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int | None = Field(default=None, strict=True, gt=0, le=1440)
    price_minor_units: int | None = Field(default=None, strict=True, ge=0, le=9007199254740991)
    active: bool | None = None

    @field_validator("name", "duration_minutes", "active")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value
