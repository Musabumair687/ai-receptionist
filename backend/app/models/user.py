from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

from .clinic import Clinic


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("display_name ~ '[^[:space:]]'", name="display_name_nonblank"),
        CheckConstraint(
            "email = lower(email) AND email <> '' AND email !~ '[[:space:]]'",
            name="email_normalized",
        ),
        CheckConstraint("role IN ('owner', 'staff')", name="role_allowed"),
        CheckConstraint(
            "(activation_token_digest IS NULL) = (activation_expires_at IS NULL)",
            name="activation_pair",
        ),
    )

    clinic_id: Mapped[UUID] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT", onupdate="RESTRICT"), index=True
    )
    display_name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, unique=True)
    role: Mapped[str] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_hash: Mapped[str | None] = mapped_column(Text)
    activation_token_digest: Mapped[str | None] = mapped_column(String(64), unique=True)
    activation_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    clinic: Mapped[Clinic] = relationship()
