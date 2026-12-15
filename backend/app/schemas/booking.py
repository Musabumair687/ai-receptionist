from datetime import date
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, model_validator

from .settings import BusinessHours


class TimeOff(BaseModel):
    model_config = ConfigDict(extra="forbid")

    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def ordered(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("Time off must end after it starts")
        return self


class PractitionerWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=150, pattern=r"^[^\x00]*$")
    profile: str | None = Field(default=None, max_length=2000, pattern=r"^[^\x00]*$")
    working_hours: BusinessHours
    time_off: list[TimeOff] = Field(default_factory=list, max_length=100)
    service_ids: set[UUID] = Field(max_length=100)
    active: bool = True


class BookingRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    buffer_minutes: int = Field(default=0, ge=0, le=120)
    advance_minutes: int = Field(default=60, ge=0, le=10080)
    days_ahead: int = Field(default=30, ge=1, le=180)
    cancellation_notice_hours: int = Field(default=48, ge=0, le=336)
    deposit_required_service_ids: set[UUID] = Field(default_factory=set, max_length=100)


class AvailabilityQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_id: UUID
    day: date
    practitioner_id: UUID | None = None


class Slot(BaseModel):
    practitioner_id: UUID
    practitioner_name: str
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    token: str


class BookingSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    token: str = Field(min_length=10, max_length=1600)


class StaffBooking(BookingSelection):
    contact_id: UUID


class VisitorBooking(BookingSelection):
    display_name: str = Field(min_length=1, max_length=150, pattern=r"^[^\x00]*$")
    email: EmailStr

    @model_validator(mode="after")
    def validate_name(self):
        self.display_name = self.display_name.strip()
        if not self.display_name:
            raise ValueError("Enter your name to book")
        return self


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID
    practitioner_id: UUID | None
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    status: str
