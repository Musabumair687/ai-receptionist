from sqlalchemy import select

from app.models import Contact, Conversation

from .pagination import paginate


def get_conversation(db, clinic_id, conversation_id, *, lock=False):
    statement = (
        select(Conversation).join(Contact)
        .where(Conversation.id == conversation_id, Contact.clinic_id == clinic_id)
    )
    if lock:
        statement = statement.with_for_update(of=Conversation).execution_options(populate_existing=True)
    return db.scalar(statement)


def list_conversations(db, clinic_id, filters):
    statement = select(Conversation).join(Contact).where(Contact.clinic_id == clinic_id)
    if filters.contact_id:
        statement = statement.where(Conversation.contact_id == filters.contact_id)
    if filters.channel:
        statement = statement.where(Conversation.channel == filters.channel)
    if filters.status == "open":
        statement = statement.where(Conversation.closed_at.is_(None))
    elif filters.status == "closed":
        statement = statement.where(Conversation.closed_at.is_not(None))
    return paginate(db, statement, Conversation, filters, f"conversations:{clinic_id}")
