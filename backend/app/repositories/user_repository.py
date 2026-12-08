from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def find_staff(db: Session, clinic_id: UUID, user_id: UUID) -> User | None:
    return db.scalar(
        select(User).where(User.id == user_id, User.clinic_id == clinic_id, User.role == "staff")
        .with_for_update()
    )


def list_staff(db: Session, clinic_id: UUID):
    return db.scalars(
        select(User).where(User.clinic_id == clinic_id, User.role == "staff")
        .order_by(User.display_name, User.id)
    ).all()
