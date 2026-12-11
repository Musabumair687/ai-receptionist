from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .business_fields import BusinessText
from .pagination import PageQuery

Direction = Literal["inbound", "outbound", "internal"]
DeliveryStatus = Literal["pending", "sent", "delivered", "failed"]


class MessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: BusinessText = Field(min_length=1, max_length=10000)
    direction: Literal["inbound", "outbound"]
    delivery_status: DeliveryStatus | None = None

    @field_validator("content")
    @classmethod
    def nonblank(cls, content):
        if not content.strip():
            raise ValueError("Message content must contain text")
        return content

    @model_validator(mode="after")
    def outbound_delivery(self):
        if self.direction == "inbound" and self.delivery_status is not None:
            raise ValueError("Only outbound messages support delivery status")
        return self


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    content: str
    direction: Direction
    author_kind: Literal["contact", "staff", "assistant", "system"]
    author_user_id: UUID | None
    delivery_status: DeliveryStatus | None
    created_at: datetime


class MessageFilters(PageQuery):
    direction: Direction | None = None
