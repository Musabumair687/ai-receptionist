from sqlalchemy import or_, select

from app.models import Contact

from .pagination import paginate


def get_contact(db, clinic_id, contact_id, *, lock=False):
    statement = select(Contact).where(Contact.id == contact_id, Contact.clinic_id == clinic_id)
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    return db.scalar(statement)


def matching_contacts(db, clinic_id, identifiers, *, excluding=None):
    clauses = [getattr(Contact, field) == value for field, value in identifiers.items() if value]
    if not clauses:
        return []
    statement = select(Contact.id).where(Contact.clinic_id == clinic_id, or_(*clauses))
    if excluding is not None:
        statement = statement.where(Contact.id != excluding)
    return db.scalars(statement.order_by(Contact.id).limit(20)).all()


def list_contacts(db, clinic_id, filters):
    statement = select(Contact).where(Contact.clinic_id == clinic_id)
    if filters.status != "all":
        archived = Contact.archived_at.is_not(None) if filters.status == "archived" else Contact.archived_at.is_(None)
        statement = statement.where(archived)
    if filters.q:
        statement = statement.where(Contact.display_name.icontains(filters.q, autoescape=True))
    if filters.email:
        statement = statement.where(Contact.email == filters.email.lower())
    if filters.phone_e164:
        statement = statement.where(Contact.phone_e164 == filters.phone_e164)
    return paginate(db, statement, Contact, filters, f"contacts:{clinic_id}")
