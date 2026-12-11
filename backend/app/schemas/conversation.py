from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from .pagination import PageQuery

Channel = Literal["web", "phone", "sms"]
Status = Literal["open", "closed"]


class ConversationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_id: UUID
    channel: Channel


class ConversationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    contact_id: UUID
    channel: Channel
    status: Status
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ConversationFilters(PageQuery):
    contact_id: UUID | None = None
    channel: Channel | None = None
    status: Status | None = None
