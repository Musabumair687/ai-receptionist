from sqlalchemy import CheckConstraint, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Clinic(Base):
    __tablename__ = "clinics"
    __table_args__ = (
        CheckConstraint("name ~ '[^[:space:]]'", name="name_nonblank"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_format"),
        CheckConstraint(
            "email = lower(email) AND email <> '' AND email !~ '[[:space:]]'",
            name="email_normalized",
        ),
        CheckConstraint("phone_e164 ~ '^[+][1-9][0-9]{1,14}$'", name="phone_format"),
        Index("uq_clinics_singleton", text("(true)"), unique=True),
    )

    name: Mapped[str] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(Text, server_default="UTC")
    currency: Mapped[str] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    phone_e164: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    business_hours: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    ai_settings: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    booking_rules: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
