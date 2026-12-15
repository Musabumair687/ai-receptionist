from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

from .contact import Contact
from .service import Service


class Appointment(Base):
    __tablename__ = "appointments"

    contact_id: Mapped[UUID] = mapped_column(
        ForeignKey("contacts.id", ondelete="RESTRICT", onupdate="RESTRICT")
    )
    service_id: Mapped[UUID] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT", onupdate="RESTRICT"), index=True
    )
    practitioner_id: Mapped[UUID | None] = mapped_column(ForeignKey("practitioners.id", ondelete="RESTRICT"), index=True)
    request_id: Mapped[UUID | None] = mapped_column(unique=True)
    reserved_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, server_default="scheduled")

    contact: Mapped[Contact] = relationship()
    service: Mapped[Service] = relationship()

    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="time_order"),
        CheckConstraint(
            "status IN ('scheduled', 'completed', 'cancelled', 'no_show')", name="status_allowed"
        ),
        Index("ix_appointments_calendar", "starts_at", "id"),
        Index("ix_appointments_contact_history", contact_id, starts_at.desc(), "id"),
    )
