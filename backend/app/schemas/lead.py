from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .business_fields import BusinessText
from .pagination import PageQuery

LeadStatus = Literal["new", "contacted", "qualified", "converted", "lost", "closed"]
WritableStatus = Literal["new", "contacted", "qualified", "converted", "lost"]


class LeadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    contact_id: UUID
    conversation_id: UUID | None = None
    service_id: UUID | None = None
    source: BusinessText = Field(min_length=1, max_length=80)
    summary: BusinessText = Field(min_length=1, max_length=2000)


class LeadUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    service_id: UUID | None = None
    summary: BusinessText | None = Field(default=None, min_length=1, max_length=2000)
    status: WritableStatus | None = None

    @field_validator("summary", "status")
    @classmethod
    def nonnull(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class LeadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    contact_id: UUID
    conversation_id: UUID | None
    service_id: UUID | None
    source: str
    summary: str
    status: LeadStatus
    created_at: datetime
    updated_at: datetime


class LeadFilters(PageQuery):
    contact_id: UUID | None = None
    conversation_id: UUID | None = None
    service_id: UUID | None = None
    source: BusinessText | None = Field(default=None, min_length=1, max_length=80)
    status: LeadStatus | None = None
