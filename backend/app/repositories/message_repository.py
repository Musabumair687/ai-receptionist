from sqlalchemy import select

from app.models import Message

from .pagination import paginate

_AUTHORS = {"inbound": ("contact",), "outbound": ("staff", "assistant"), "internal": ("system",)}


def list_messages(db, clinic_id, conversation_id, filters):
    statement = select(Message).where(Message.conversation_id == conversation_id)
    if filters.direction:
        statement = statement.where(Message.author_kind.in_(_AUTHORS[filters.direction]))
    return paginate(db, statement, Message, filters, f"messages:{clinic_id}:{conversation_id}", newest=False)
