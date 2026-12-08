from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.dependencies.authentication import CurrentUser, Database
from app.dependencies.permissions import Owner
from app.repositories.service_repository import list_services
from app.schemas.service import ServiceCreate, ServiceResponse, ServiceUpdate
from app.services import service_service

router = APIRouter(prefix="/services", tags=["services"])


@router.get("", response_model=list[ServiceResponse])
def services(db: Database, user: CurrentUser, include_inactive: bool = False):
    if include_inactive and user.role != "owner":
        raise HTTPException(status_code=403, detail="Owner permission required")
    return list_services(db, user.clinic_id, include_inactive)


@router.post("", response_model=ServiceResponse, status_code=201)
def create(payload: ServiceCreate, db: Database, user: Owner):
    return service_service.create_service(db, user.clinic_id, payload)


@router.patch("/{service_id}", response_model=ServiceResponse)
def update(service_id: UUID, payload: ServiceUpdate, db: Database, user: Owner):
    return service_service.update_service(db, user.clinic_id, service_id, payload)
