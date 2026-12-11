from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies.authentication import CurrentUser, Database
from app.repositories.lead_repository import list_leads
from app.schemas.lead import LeadCreate, LeadFilters, LeadResponse, LeadUpdate
from app.schemas.pagination import Page
from app.services.lead_service import create_lead, require_lead, update_lead

router = APIRouter(prefix="/leads", tags=["leads"])


@router.get("", response_model=Page[LeadResponse])
def list_records(db: Database, user: CurrentUser, filters: Annotated[LeadFilters, Query()]):
    return list_leads(db, user.clinic_id, filters)


@router.post("", response_model=LeadResponse, status_code=201)
def create(payload: LeadCreate, db: Database, user: CurrentUser):
    record = create_lead(db, user.clinic_id, payload)
    db.commit()
    return record


@router.get("/{record_id}", response_model=LeadResponse)
def read(record_id: UUID, db: Database, user: CurrentUser):
    return require_lead(db, user.clinic_id, record_id)


@router.patch("/{record_id}", response_model=LeadResponse)
def update(record_id: UUID, payload: LeadUpdate, db: Database, user: CurrentUser):
    record = update_lead(db, user.clinic_id, record_id, payload)
    db.commit()
    return record
