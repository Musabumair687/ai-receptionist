from app.core.exceptions import conflict, missing
from app.models import Lead
from app.repositories.lead_repository import get_lead
from app.repositories.service_repository import get_service

from .contact_service import require_active_contact, require_contact
from .conversation_service import require_conversation

_TRANSITIONS = {
    "new": {"contacted", "qualified", "lost"},
    "contacted": {"qualified", "lost"},
    "qualified": {"converted", "lost"},
}


def require_lead(db, clinic_id, lead_id, *, lock=False):
    lead = get_lead(db, clinic_id, lead_id, lock=lock)
    if lead is None:
        raise missing("Lead")
    return lead


def _validate_service(db, clinic_id, service_id):
    if service_id is None:
        return
    service = get_service(db, clinic_id, service_id, lock=True)
    if service is None:
        raise missing("Service")
    if service.archived_at is not None:
        raise conflict("service_archived", "Choose an active service")


def create_lead(db, clinic_id, payload):
    contact = require_contact(db, clinic_id, payload.contact_id, lock=True)
    require_active_contact(contact)
    if payload.conversation_id is not None:
        conversation = require_conversation(db, clinic_id, payload.conversation_id)
        if conversation.contact_id != contact.id:
            raise conflict("lead_contact_mismatch", "The conversation belongs to a different contact")
    _validate_service(db, clinic_id, payload.service_id)
    lead = Lead(**payload.model_dump())
    db.add(lead)
    db.flush()
    return lead


def update_lead(db, clinic_id, lead_id, payload):
    lead = require_lead(db, clinic_id, lead_id, lock=True)
    fields = payload.model_dump(exclude_unset=True)
    status = fields.get("status", lead.status)
    if status != lead.status and status not in _TRANSITIONS.get(lead.status, ()):
        raise conflict("invalid_lead_transition", "This lead status transition is not allowed")
    if "service_id" in fields and fields["service_id"] != lead.service_id:
        _validate_service(db, clinic_id, fields["service_id"])
    for field, value in fields.items():
        setattr(lead, field, value)
    db.flush()
    return lead
