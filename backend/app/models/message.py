from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

from .conversation import Conversation
from .user import User


class Message(Base):
    __tablename__ = "messages"

    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="RESTRICT", onupdate="RESTRICT")
    )
    author_kind: Mapped[str] = mapped_column(Text)
    author_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="RESTRICT")
    )
    content: Mapped[str] = mapped_column(Text)
    delivery_status: Mapped[str | None] = mapped_column(Text)

    conversation: Mapped[Conversation] = relationship()
    author_user: Mapped[User | None] = relationship()

    __table_args__ = (
        CheckConstraint(
            "author_kind IN ('contact', 'staff', 'assistant', 'system')", name="author_kind_allowed"
        ),
        CheckConstraint("(author_kind = 'staff') = (author_user_id IS NOT NULL)", name="staff_author"),
        CheckConstraint("content ~ '[^[:space:]]'", name="content_nonblank"),
        CheckConstraint(
            "delivery_status IS NULL OR (author_kind IN ('staff', 'assistant') "
            "AND delivery_status IN ('pending', 'sent', 'delivered', 'failed'))",
            name="delivery_status_allowed",
        ),
        Index("ix_messages_transcript", "conversation_id", "created_at", "id"),
        Index("ix_messages_author_user_id", author_user_id, postgresql_where=author_user_id.is_not(None)),
    )

    @property
    def direction(self) -> str:
        return {
            "contact": "inbound",
            "staff": "outbound",
            "assistant": "outbound",
            "system": "internal",
        }[self.author_kind]
