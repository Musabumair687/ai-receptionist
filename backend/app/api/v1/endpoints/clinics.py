from fastapi import APIRouter

from app.dependencies.authentication import CurrentUser, Database
from app.dependencies.permissions import Owner
from app.repositories.clinic_repository import clinic_for_user
from app.schemas.clinic import ClinicResponse, ClinicUpdate
from app.schemas.settings import AISettings, BusinessHours
from app.services import clinic_service

router = APIRouter(prefix="/clinics/me", tags=["clinic"])


@router.get("", response_model=ClinicResponse)
def profile(db: Database, user: CurrentUser):
    return clinic_for_user(db, user.clinic_id)


@router.patch("", response_model=ClinicResponse)
def update(payload: ClinicUpdate, db: Database, user: Owner):
    return clinic_service.update_profile(db, user.clinic_id, payload)


@router.get("/business-hours")
def business_hours(db: Database, user: CurrentUser) -> BusinessHours:
    return BusinessHours.model_validate(clinic_for_user(db, user.clinic_id).business_hours)


@router.put("/business-hours")
def update_hours(payload: BusinessHours, db: Database, user: Owner) -> BusinessHours:
    return clinic_service.save_hours(db, user.clinic_id, payload)


@router.get("/ai-settings")
def ai_settings(db: Database, user: Owner) -> AISettings:
    return AISettings.model_validate(clinic_for_user(db, user.clinic_id).ai_settings)


@router.put("/ai-settings")
def update_ai(payload: AISettings, db: Database, user: Owner) -> AISettings:
    return clinic_service.save_ai_settings(db, user.clinic_id, payload)
