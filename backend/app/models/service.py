from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

from .clinic import Clinic


class Service(Base):
    __tablename__ = "services"

    clinic_id: Mapped[UUID] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT", onupdate="RESTRICT")
    )
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    duration_minutes: Mapped[int]
    price_minor_units: Mapped[int | None] = mapped_column(BigInteger)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    clinic: Mapped[Clinic] = relationship()

    __table_args__ = (
        CheckConstraint("name ~ '[^[:space:]]'", name="name_nonblank"),
        CheckConstraint("duration_minutes > 0", name="duration_positive"),
        CheckConstraint("price_minor_units >= 0", name="price_nonnegative"),
        Index("uq_services_clinic_name", clinic_id, func.lower(func.btrim(name)), unique=True),
    )
