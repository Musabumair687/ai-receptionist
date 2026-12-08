from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import Settings
from app.models import User
from app.repositories.auth_repository import revoke_user_sessions
from app.repositories.user_repository import find_staff
from app.schemas.user import StaffActivation, StaffCreate, StaffUpdate, UserResponse


def _staff(db: Session, clinic_id: UUID, user_id: UUID) -> User:
    user = find_staff(db, clinic_id, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Staff member not found")
    return user


def _issue_activation(db: Session, user: User, settings: Settings) -> StaffActivation:
    security.signing_key(settings)
    now = datetime.now(UTC)
    token = security.new_opaque_token()
    user.activation_token_digest = security.token_digest(token)
    user.activation_expires_at = now + security.ACTIVATION_LIFETIME
    user.password_hash = None
    if user.id is not None:
        revoke_user_sessions(db, user, now)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_users_email":
            raise HTTPException(status_code=409, detail="A user with this email already exists") from None
        raise
    return StaffActivation(
        user=UserResponse.model_validate(user),
        activation_url=f"{settings.auth_browser_origin}/activate#token={token}",
    )


def create_staff(db: Session, clinic_id: UUID, payload: StaffCreate, settings: Settings):
    user = User(clinic_id=clinic_id, role="staff", **payload.model_dump())
    db.add(user)
    return _issue_activation(db, user, settings)


def reissue_activation(db: Session, clinic_id: UUID, user_id: UUID, settings: Settings):
    user = _staff(db, clinic_id, user_id)
    if user.archived_at is not None:
        raise HTTPException(status_code=409, detail="Restore this staff account first")
    return _issue_activation(db, user, settings)


def update_staff(db: Session, clinic_id: UUID, user_id: UUID, payload: StaffUpdate) -> User:
    user = _staff(db, clinic_id, user_id)
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.active is False:
        now = datetime.now(UTC)
        user.archived_at = user.archived_at or now
        user.activation_token_digest = None
        user.activation_expires_at = None
        revoke_user_sessions(db, user, now)
    elif payload.active is True:
        user.archived_at = None
    db.commit()
    return user
