from sqlalchemy import func

from app.core.exceptions import missing
from app.models import Conversation
from app.repositories.conversation_repository import get_conversation

from .contact_service import require_active_contact, require_contact


def require_conversation(db, clinic_id, conversation_id, *, lock=False):
    conversation = get_conversation(db, clinic_id, conversation_id, lock=lock)
    if conversation is None:
        raise missing("Conversation")
    return conversation


def lock_conversation(db, clinic_id, conversation_id):
    conversation = require_conversation(db, clinic_id, conversation_id)
    # State-changing operations always lock contact before conversation.
    contact = require_contact(db, clinic_id, conversation.contact_id, lock=True)
    return contact, require_conversation(db, clinic_id, conversation_id, lock=True)


def create_conversation(db, clinic_id, payload):
    contact = require_contact(db, clinic_id, payload.contact_id, lock=True)
    require_active_contact(contact)
    conversation = Conversation(contact_id=contact.id, channel=payload.channel)
    db.add(conversation)
    db.flush()
    return conversation


def update_conversation(db, clinic_id, conversation_id, payload):
    contact, conversation = lock_conversation(db, clinic_id, conversation_id)
    if payload.status == "open":
        require_active_contact(contact)
        conversation.closed_at = None
    elif conversation.closed_at is None:
        conversation.closed_at = db.scalar(func.greatest(func.clock_timestamp(), conversation.created_at))
    db.flush()
    return conversation
