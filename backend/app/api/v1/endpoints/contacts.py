from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies.authentication import CurrentUser, Database
from app.dependencies.permissions import require_owner
from app.repositories.contact_repository import list_contacts
from app.schemas.contact import ContactCreate, ContactFilters, ContactResponse, ContactUpdate
from app.schemas.pagination import Page
from app.services.contact_service import create_contact, require_contact, update_contact

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("", response_model=Page[ContactResponse])
def list_records(db: Database, user: CurrentUser, filters: Annotated[ContactFilters, Query()]):
    return list_contacts(db, user.clinic_id, filters)


@router.post("", response_model=ContactResponse, status_code=201)
def create(payload: ContactCreate, db: Database, user: CurrentUser):
    record = create_contact(db, user.clinic_id, payload)
    db.commit()
    return record


@router.get("/{record_id}", response_model=ContactResponse)
def read(record_id: UUID, db: Database, user: CurrentUser):
    return require_contact(db, user.clinic_id, record_id)


@router.patch("/{record_id}", response_model=ContactResponse)
def update(record_id: UUID, payload: ContactUpdate, db: Database, user: CurrentUser):
    if payload.active is not None:
        require_owner(user)
    record = update_contact(db, user.clinic_id, record_id, payload)
    db.commit()
    return record
