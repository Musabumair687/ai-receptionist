from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies.authentication import CurrentUser, Database
from app.repositories.message_repository import list_messages
from app.schemas.message import MessageCreate, MessageFilters, MessageResponse
from app.schemas.pagination import Page
from app.services.conversation_service import require_conversation
from app.services.message_service import append_message

router = APIRouter(prefix="/conversations/{conversation_id}/messages", tags=["messages"])


@router.get("", response_model=Page[MessageResponse])
def history(
    conversation_id: UUID, db: Database, user: CurrentUser,
    filters: Annotated[MessageFilters, Query()],
):
    require_conversation(db, user.clinic_id, conversation_id)
    return list_messages(db, user.clinic_id, conversation_id, filters)


@router.post("", response_model=MessageResponse, status_code=201)
def append(conversation_id: UUID, payload: MessageCreate, db: Database, user: CurrentUser):
    message = append_message(db, user, conversation_id, payload)
    db.commit()
    return message
