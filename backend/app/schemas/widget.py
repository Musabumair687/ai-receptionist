from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from .receptionist import IncomingTurn

WidgetMessageCreate = IncomingTurn


class WidgetBranding(BaseModel):
    clinic_name: str
    assistant_name: str
    welcome: str
    color: str
    position: Literal["left", "right"]
    logo_path: str


class WidgetMessage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    author_kind: Literal["contact", "assistant"]
    content: str
    created_at: datetime
