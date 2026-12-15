from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.dependencies.authentication import AppSettings, CurrentUser, Database
from app.dependencies.permissions import Owner
from app.models import Appointment, Contact, Practitioner, PractitionerService
from app.repositories.clinic_repository import clinic_for_user
from app.schemas.booking import (
    AvailabilityQuery, BookingResponse, BookingRules, BookingSelection, PractitionerWrite, Slot, StaffBooking,
)
from app.services import booking_service

router = APIRouter(tags=["booking"])


def practitioner_details(db, row):
    return {"id": row.id, "name": row.name, "profile": row.profile, "active": row.archived_at is None,
            "working_hours": row.working_hours, "time_off": row.time_off,
            "service_ids": list(db.scalars(select(PractitionerService.service_id).where(
                PractitionerService.practitioner_id == row.id,
            )))}


@router.get("/practitioners")
def practitioners(db: Database, user: CurrentUser):
    return [practitioner_details(db, row) for row in db.scalars(select(Practitioner).where(
        Practitioner.clinic_id == user.clinic_id,
    ).order_by(Practitioner.name, Practitioner.id))]


@router.post("/practitioners", status_code=201)
def create_practitioner(payload: PractitionerWrite, db: Database, user: Owner):
    row = booking_service.save_practitioner(db, user.clinic_id, payload)
    data = practitioner_details(db, row)
    db.commit()
    return data


@router.put("/practitioners/{practitioner_id}")
def edit_practitioner(practitioner_id: UUID, payload: PractitionerWrite, db: Database, user: Owner):
    row = booking_service.save_practitioner(db, user.clinic_id, payload, practitioner_id)
    data = practitioner_details(db, row)
    db.commit()
    return data


@router.get("/booking-rules", response_model=BookingRules)
def rules(db: Database, user: CurrentUser):
    return BookingRules.model_validate(clinic_for_user(db, user.clinic_id).booking_rules)


@router.put("/booking-rules", response_model=BookingRules)
def configure(payload: BookingRules, db: Database, user: Owner):
    clinic = clinic_for_user(db, user.clinic_id, lock=True)
    clinic.booking_rules = payload.model_dump(mode="json")
    db.commit()
    return payload


@router.get("/availability", response_model=list[Slot])
def slots(query: Annotated[AvailabilityQuery, Query()], db: Database, user: CurrentUser, settings: AppSettings):
    return booking_service.availability(db, user.clinic_id, settings, query)


@router.get("/appointments", response_model=list[BookingResponse])
def appointments(db: Database, user: CurrentUser, offset: Annotated[int, Query(ge=0)] = 0):
    return list(db.scalars(select(Appointment).join(Contact, Contact.id == Appointment.contact_id).where(
        Contact.clinic_id == user.clinic_id,
    ).order_by(Appointment.starts_at.desc(), Appointment.id).offset(offset).limit(100)))


@router.get("/appointments/{appointment_id}", response_model=BookingResponse)
def get_booking(appointment_id: UUID, db: Database, user: CurrentUser):
    return booking_service.appointment(db, user.clinic_id, appointment_id)


@router.post("/appointments", response_model=BookingResponse, status_code=201)
def create_booking(payload: StaffBooking, db: Database, user: CurrentUser, settings: AppSettings):
    row = booking_service.change_booking(db, user.clinic_id, settings, payload.contact_id, payload)
    db.commit()
    return row


@router.post("/appointments/{appointment_id}/cancel", response_model=BookingResponse)
def cancel(appointment_id: UUID, db: Database, user: CurrentUser):
    row = booking_service.cancel_booking(db, user.clinic_id, appointment_id)
    db.commit()
    return row


@router.post("/appointments/{appointment_id}/reschedule", response_model=BookingResponse)
def reschedule(appointment_id: UUID, payload: BookingSelection, db: Database, user: CurrentUser, settings: AppSettings):
    row = booking_service.appointment(db, user.clinic_id, appointment_id)
    row = booking_service.change_booking(db, user.clinic_id, settings, row.contact_id, payload, appointment_id)
    db.commit()
    return row
