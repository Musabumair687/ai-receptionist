from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

from .contact import Contact
from .conversation import Conversation
from .service import Service


class Lead(Base):
    __tablename__ = "leads"

    contact_id: Mapped[UUID] = mapped_column(
        ForeignKey("contacts.id", ondelete="RESTRICT", onupdate="RESTRICT")
    )
    conversation_id: Mapped[UUID | None] = mapped_column()
    service_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT", onupdate="RESTRICT")
    )
    source: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="new")

    contact: Mapped[Contact] = relationship()
    conversation: Mapped[Conversation | None] = relationship(
        primaryjoin="and_(foreign(Lead.conversation_id) == Conversation.id, "
        "Lead.contact_id == Conversation.contact_id)"
    )
    service: Mapped[Service | None] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(
            ["conversation_id", "contact_id"], ["conversations.id", "conversations.contact_id"],
            ondelete="RESTRICT", onupdate="RESTRICT", match="SIMPLE",
        ),
        CheckConstraint("source ~ '[^[:space:]]'", name="source_nonblank"),
        CheckConstraint("summary ~ '[^[:space:]]'", name="summary_nonblank"),
        CheckConstraint(
            "status IN ('new', 'contacted', 'qualified', 'converted', 'lost', 'closed')",
            name="status_allowed",
        ),
        Index("ix_leads_contact_history", "contact_id", text("created_at DESC"), "id"),
        Index(
            "ix_leads_conversation_contact", conversation_id, contact_id,
            postgresql_where=conversation_id.is_not(None),
        ),
        Index("ix_leads_service_id", service_id, postgresql_where=service_id.is_not(None)),
        Index("ix_leads_status_queue", "status", text("created_at DESC"), "id"),
    )
