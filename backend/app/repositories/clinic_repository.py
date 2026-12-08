from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Clinic


def clinic_for_user(db: Session, clinic_id: UUID, *, lock: bool = False) -> Clinic:
    clinic = db.get(Clinic, clinic_id, with_for_update=lock)
    if clinic is None:
        raise HTTPException(status_code=404, detail="Clinic not found")
    return clinic
