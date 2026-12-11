from sqlalchemy import select

from app.models import Contact, Lead

from .pagination import paginate


def get_lead(db, clinic_id, lead_id, *, lock=False):
    statement = select(Lead).join(Contact).where(Lead.id == lead_id, Contact.clinic_id == clinic_id)
    if lock:
        statement = statement.with_for_update(of=Lead).execution_options(populate_existing=True)
    return db.scalar(statement)


def list_leads(db, clinic_id, filters):
    statement = select(Lead).join(Contact).where(Contact.clinic_id == clinic_id)
    for field in ("contact_id", "conversation_id", "service_id", "status", "source"):
        value = getattr(filters, field)
        if value is not None:
            statement = statement.where(getattr(Lead, field) == value)
    return paginate(db, statement, Lead, filters, f"leads:{clinic_id}")
