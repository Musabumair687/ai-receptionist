from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

from .clinic import Clinic


class KnowledgeSource(Base):
    __tablename__ = "knowledge_sources"

    clinic_id: Mapped[UUID] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT", onupdate="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(Text)
    locator: Mapped[str | None] = mapped_column(Text)
    inline_text: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    clinic: Mapped[Clinic] = relationship()

    __table_args__ = (
        CheckConstraint("title ~ '[^[:space:]]'", name="title_nonblank"),
        CheckConstraint(
            "(source_type IN ('url', 'file') AND locator IS NOT NULL "
            "AND locator ~ '[^[:space:]]' AND inline_text IS NULL) OR "
            "(source_type = 'inline' AND locator IS NULL AND inline_text IS NOT NULL "
            "AND inline_text ~ '[^[:space:]]')",
            name="source_fields",
        ),
        Index(
            "uq_knowledge_sources_locator", clinic_id, source_type, locator,
            unique=True, postgresql_where=locator.is_not(None),
        ),
    )

    @property
    def status(self) -> str:
        return "archived" if self.archived_at is not None else "active"
