from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Service


def list_services(db: Session, clinic_id: UUID, include_inactive: bool):
    statement = select(Service).where(Service.clinic_id == clinic_id)
    if not include_inactive:
        statement = statement.where(Service.archived_at.is_(None))
    return db.scalars(statement.order_by(Service.name, Service.id)).all()


def get_service(db: Session, clinic_id: UUID, service_id: UUID, *, lock: bool = False) -> Service | None:
    statement = select(Service).where(Service.id == service_id, Service.clinic_id == clinic_id)
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    return db.scalar(statement)


def clinic_has_priced_services(db: Session, clinic_id: UUID) -> bool:
    return db.scalar(
        select(Service.id).where(
            Service.clinic_id == clinic_id, Service.price_minor_units.is_not(None)
        ).limit(1)
    ) is not None
