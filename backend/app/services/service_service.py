from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Service
from app.repositories.clinic_repository import clinic_for_user
from app.repositories.service_repository import get_service
from app.schemas.service import ServiceCreate, ServiceUpdate


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_services_clinic_name":
            raise HTTPException(status_code=409, detail="A service with this name already exists") from None
        raise


def create_service(db: Session, clinic_id: UUID, payload: ServiceCreate) -> Service:
    clinic_for_user(db, clinic_id, lock=True)
    service = Service(clinic_id=clinic_id, **payload.model_dump())
    db.add(service)
    _commit(db)
    return service


def update_service(db: Session, clinic_id: UUID, service_id: UUID, payload: ServiceUpdate) -> Service:
    clinic_for_user(db, clinic_id, lock=True)
    service = get_service(db, clinic_id, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="Service not found")

    fields = payload.model_dump(exclude_unset=True)
    active = fields.pop("active", None)
    if active is True:
        service.archived_at = None
    elif active is False and service.archived_at is None:
        service.archived_at = datetime.now(UTC)
    for key, value in fields.items():
        setattr(service, key, value)
    _commit(db)
    return service
