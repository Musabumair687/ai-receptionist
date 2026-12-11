from datetime import UTC, datetime

from app.core.exceptions import conflict, missing
from app.models import Contact
from app.repositories.clinic_repository import clinic_for_user
from app.repositories.contact_repository import get_contact, matching_contacts


def require_contact(db, clinic_id, contact_id, *, lock=False):
    contact = get_contact(db, clinic_id, contact_id, lock=lock)
    if contact is None:
        raise missing("Contact")
    return contact


def require_active_contact(contact):
    if contact.archived_at is not None:
        raise conflict("contact_archived", "The contact is archived")


def _check_identity(db, clinic_id, data, allow_shared_identity, *, excluding=None):
    keys = {field: data.get(field) for field in ("email", "phone_e164")}
    if allow_shared_identity:
        return
    matches = matching_contacts(db, clinic_id, keys, excluding=excluding)
    if matches:
        raise conflict(
            "possible_duplicate_contact",
            "Use the existing record or confirm that the identifier is shared",
            candidate_ids=[str(record_id) for record_id in matches],
        )


def create_contact(db, clinic_id, payload):
    # A clinic row lock also covers the case where no matching contact exists yet.
    clinic_for_user(db, clinic_id, lock=True)
    fields = payload.model_dump(exclude={"allow_shared_identity"})
    _check_identity(db, clinic_id, fields, payload.allow_shared_identity)
    contact = Contact(clinic_id=clinic_id, **fields)
    db.add(contact)
    db.flush()
    return contact


def update_contact(db, clinic_id, contact_id, payload):
    clinic_for_user(db, clinic_id, lock=True)
    contact = require_contact(db, clinic_id, contact_id, lock=True)
    fields = payload.model_dump(exclude_unset=True, exclude={"allow_shared_identity", "active"})
    if payload.active is not True and fields:
        require_active_contact(contact)
    changed = {field: value for field, value in fields.items() if getattr(contact, field) != value}
    _check_identity(db, clinic_id, changed, payload.allow_shared_identity, excluding=contact.id)
    for field, value in changed.items():
        setattr(contact, field, value)
    if payload.active is True:
        contact.archived_at = None
    elif payload.active is False and contact.archived_at is None:
        contact.archived_at = datetime.now(UTC)
    db.flush()
    return contact
