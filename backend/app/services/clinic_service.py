from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Clinic
from app.repositories.clinic_repository import clinic_for_user
from app.repositories.service_repository import clinic_has_priced_services
from app.schemas.clinic import ClinicUpdate
from app.schemas.settings import AISettings, BusinessHours


def update_profile(db: Session, clinic_id: UUID, payload: ClinicUpdate) -> Clinic:
    clinic = clinic_for_user(db, clinic_id, lock=True)
    fields = payload.model_dump(exclude_unset=True)
    if (
        "currency" in fields and fields["currency"] != clinic.currency
        and clinic_has_priced_services(db, clinic.id)
    ):
        raise HTTPException(status_code=409, detail="Remove service prices before changing currency")
    for key, value in fields.items():
        setattr(clinic, key, value)
    db.commit()
    return clinic


def save_hours(db: Session, clinic_id: UUID, hours: BusinessHours) -> BusinessHours:
    clinic = clinic_for_user(db, clinic_id, lock=True)
    clinic.business_hours = hours.model_dump()
    db.commit()
    return hours


def save_ai_settings(db: Session, clinic_id: UUID, settings: AISettings) -> AISettings:
    clinic = clinic_for_user(db, clinic_id, lock=True)
    clinic.ai_settings = settings.model_dump()
    db.commit()
    return settings
