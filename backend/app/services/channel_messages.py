from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.schemas.receptionist import ReceptionistRequest
from app.schemas.widget import WidgetMessageCreate


class IncomingChannelMessage(BaseModel):
    channel: Literal["website", "whatsapp", "instagram"]
    turn: ReceptionistRequest


def normalize_message(
    channel: Literal["website", "whatsapp", "instagram"],
    conversation_id: UUID,
    payload: WidgetMessageCreate,
) -> IncomingChannelMessage:
    """Normalize website messages and simulated social payloads for the same engine."""
    return IncomingChannelMessage(
        channel=channel,
        turn=ReceptionistRequest(conversation_id=conversation_id, **payload.model_dump()),
    )
