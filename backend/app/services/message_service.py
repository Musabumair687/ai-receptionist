from sqlalchemy import func

from app.core.exceptions import conflict
from app.models import Message

from .contact_service import require_active_contact
from .conversation_service import lock_conversation


def append_message(db, user, conversation_id, payload):
    contact, conversation = lock_conversation(db, user.clinic_id, conversation_id)
    require_active_contact(contact)
    if conversation.closed_at is not None:
        raise conflict("conversation_closed", "Reopen this conversation before adding messages")
    outbound = payload.direction == "outbound"
    recorded_at = db.scalar(func.clock_timestamp())
    message = Message(
        conversation_id=conversation.id,
        author_kind="staff" if outbound else "contact",
        author_user_id=user.id if outbound else None,
        content=payload.content,
        delivery_status=payload.delivery_status,
        created_at=recorded_at,
        updated_at=recorded_at,
    )
    db.add(message)
    db.flush()
    return message
