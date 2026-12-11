from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies.authentication import CurrentUser, Database
from app.repositories.conversation_repository import list_conversations
from app.schemas.conversation import ConversationCreate, ConversationFilters, ConversationResponse, ConversationUpdate
from app.schemas.pagination import Page
from app.services.conversation_service import create_conversation, require_conversation, update_conversation

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=Page[ConversationResponse])
def list_records(db: Database, user: CurrentUser, filters: Annotated[ConversationFilters, Query()]):
    return list_conversations(db, user.clinic_id, filters)


@router.post("", response_model=ConversationResponse, status_code=201)
def create(payload: ConversationCreate, db: Database, user: CurrentUser):
    record = create_conversation(db, user.clinic_id, payload)
    db.commit()
    return record


@router.get("/{record_id}", response_model=ConversationResponse)
def read(record_id: UUID, db: Database, user: CurrentUser):
    return require_conversation(db, user.clinic_id, record_id)


@router.patch("/{record_id}", response_model=ConversationResponse)
def update(record_id: UUID, payload: ConversationUpdate, db: Database, user: CurrentUser):
    record = update_conversation(db, user.clinic_id, record_id, payload)
    db.commit()
    return record
