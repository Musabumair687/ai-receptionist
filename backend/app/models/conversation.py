from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

from .contact import Contact


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("id", "contact_id"),
        CheckConstraint("channel IN ('web', 'phone', 'sms')", name="channel_allowed"),
        CheckConstraint("closed_at >= created_at", name="closed_after_creation"),
        Index("ix_conversations_contact_history", "contact_id", text("created_at DESC"), "id"),
    )

    contact_id: Mapped[UUID] = mapped_column(
        ForeignKey("contacts.id", ondelete="RESTRICT", onupdate="RESTRICT")
    )
    channel: Mapped[str] = mapped_column(Text)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    contact: Mapped[Contact] = relationship()

    @property
    def status(self) -> str:
        return "closed" if self.closed_at is not None else "open"
