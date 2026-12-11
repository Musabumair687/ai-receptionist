from app.core.exceptions import conflict
from app.schemas.conversation import ConversationCreate
from app.schemas.lead import LeadCreate
from app.schemas.message import MessageCreate

from .contact_service import create_contact, require_contact
from .conversation_service import create_conversation, require_conversation
from .lead_service import create_lead, require_lead, update_lead
from .message_service import append_message


def record_intake(
    db, user, *, channel, content, contact_id=None, new_contact=None,
    conversation_id=None, new_lead=None, lead_id=None, lead_update=None,
):
    """Record the explicit intake choices atomically inside the caller's transaction."""
    if (contact_id is None) == (new_contact is None):
        raise ValueError("Supply either an existing contact or new contact details")
    if (lead_id is None) != (lead_update is None) or (new_lead is not None and lead_id is not None):
        raise ValueError("Supply either a new lead or an existing lead and its changes")

    with db.begin_nested():
        clinic_id = user.clinic_id
        contact = (
            create_contact(db, clinic_id, new_contact) if new_contact is not None
            else require_contact(db, clinic_id, contact_id, lock=True)
        )
        if conversation_id is None:
            conversation = create_conversation(
                db, clinic_id, ConversationCreate(contact_id=contact.id, channel=channel)
            )
        else:
            conversation = require_conversation(db, clinic_id, conversation_id)
            if conversation.contact_id != contact.id or conversation.channel != channel:
                raise conflict("intake_conversation_mismatch", "Conversation does not match this intake")
        message = append_message(
            db, user, conversation.id, MessageCreate(content=content, direction="inbound")
        )
        lead = None
        if new_lead is not None:
            lead = create_lead(db, clinic_id, LeadCreate(
                **new_lead, contact_id=contact.id, conversation_id=conversation.id
            ))
        elif lead_id is not None:
            existing = require_lead(db, clinic_id, lead_id, lock=True)
            if existing.contact_id != contact.id:
                raise conflict("lead_contact_mismatch", "The lead belongs to a different contact")
            lead = update_lead(db, clinic_id, lead_id, lead_update)
        return contact, conversation, message, lead
