from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

from .clinic import Clinic


class Contact(Base):
    __tablename__ = "contacts"

    clinic_id: Mapped[UUID] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT", onupdate="RESTRICT"), index=True
    )
    display_name: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    phone_e164: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    clinic: Mapped[Clinic] = relationship()

    __table_args__ = (
        CheckConstraint(
            "email = lower(email) AND email <> '' AND email !~ '[[:space:]]'",
            name="email_normalized",
        ),
        CheckConstraint("phone_e164 ~ '^[+][1-9][0-9]{1,14}$'", name="phone_format"),
        Index("ix_contacts_email", email, postgresql_where=email.is_not(None)),
        Index("ix_contacts_phone_e164", phone_e164, postgresql_where=phone_e164.is_not(None)),
    )
