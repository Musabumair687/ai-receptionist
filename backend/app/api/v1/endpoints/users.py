from uuid import UUID

from fastapi import APIRouter, Response

from app.dependencies.authentication import AppSettings, Database
from app.dependencies.permissions import Owner
from app.repositories.user_repository import list_staff
from app.schemas.user import StaffActivation, StaffCreate, StaffUpdate, UserResponse
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserResponse])
def staff(db: Database, owner: Owner):
    return list_staff(db, owner.clinic_id)


@router.post("", status_code=201)
def create(
    payload: StaffCreate, response: Response, db: Database, owner: Owner, settings: AppSettings
) -> StaffActivation:
    response.headers["Cache-Control"] = "no-store"
    return user_service.create_staff(db, owner.clinic_id, payload, settings)


@router.patch("/{user_id}", response_model=UserResponse)
def update(user_id: UUID, payload: StaffUpdate, db: Database, owner: Owner):
    return user_service.update_staff(db, owner.clinic_id, user_id, payload)


@router.post("/{user_id}/activation")
def activation(
    user_id: UUID, response: Response, db: Database, owner: Owner, settings: AppSettings
) -> StaffActivation:
    response.headers["Cache-Control"] = "no-store"
    return user_service.reissue_activation(db, owner.clinic_id, user_id, settings)
