from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Practitioner(Base):
    __tablename__ = "practitioners"

    clinic_id: Mapped[UUID] = mapped_column(ForeignKey("clinics.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(Text)
    profile: Mapped[str | None] = mapped_column(Text)
    working_hours: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    time_off: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PractitionerService(Base):
    __tablename__ = "practitioner_services"

    practitioner_id: Mapped[UUID] = mapped_column(ForeignKey("practitioners.id", ondelete="RESTRICT"))
    service_id: Mapped[UUID] = mapped_column(ForeignKey("services.id", ondelete="RESTRICT"))

    __table_args__ = (UniqueConstraint("practitioner_id", "service_id"),)
