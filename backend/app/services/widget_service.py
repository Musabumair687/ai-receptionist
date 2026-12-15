from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import new_opaque_token, token_digest
from app.models import Clinic, Contact, Conversation, Message, WidgetSession
from app.schemas.contact import ContactCreate
from app.schemas.conversation import ConversationCreate, ConversationUpdate

from .contact_service import create_contact
from .conversation_service import create_conversation, update_conversation

SESSION_TTL = timedelta(days=7)


def installation_clinic(db: Session) -> Clinic:
    clinic = db.scalars(select(Clinic)).one_or_none()
    if clinic is None:
        raise HTTPException(503, detail="Website chat is waiting for clinic setup")
    return clinic


def find_session(db: Session, token: str | None, clinic_id: UUID) -> WidgetSession | None:
    if not token or len(token) != 43:
        return None
    return db.scalar(
        select(WidgetSession)
        .join(Conversation, Conversation.id == WidgetSession.conversation_id)
        .join(Contact, Contact.id == Conversation.contact_id)
        .where(
            WidgetSession.token_hash == token_digest(token),
            WidgetSession.expires_at > datetime.now(UTC),
            WidgetSession.revoked_at.is_(None),
            Contact.clinic_id == clinic_id,
            Contact.archived_at.is_(None),
            Conversation.closed_at.is_(None),
        )
    )


def require_session(db: Session, token: str | None, clinic_id: UUID) -> WidgetSession:
    session = find_session(db, token, clinic_id)
    if session is None:
        raise HTTPException(401, detail="Your chat session has expired")
    return session


def start_session(db: Session, clinic_id: UUID) -> str:
    contact = create_contact(db, clinic_id, ContactCreate())
    conversation = create_conversation(db, clinic_id, ConversationCreate(contact_id=contact.id, channel="web"))
    token = new_opaque_token()
    db.add(WidgetSession(
        token_hash=token_digest(token),
        conversation_id=conversation.id,
        expires_at=datetime.now(UTC) + SESSION_TTL,
    ))
    db.commit()
    return token


def chat_history(db: Session, conversation_id: UUID) -> list[Message]:
    rows = db.scalars(
        select(Message).where(
            Message.conversation_id == conversation_id,
            Message.author_kind.in_(("contact", "assistant")),
        ).order_by(Message.created_at.desc(), Message.id.desc()).limit(100)
    ).all()
    return list(reversed(rows))


def end_session(db: Session, clinic_id: UUID, session: WidgetSession) -> None:
    update_conversation(db, clinic_id, session.conversation_id, ConversationUpdate(status="closed"))
    session.revoked_at = datetime.now(UTC)
    db.commit()
