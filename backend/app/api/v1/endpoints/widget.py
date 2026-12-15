from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import select

from app.dependencies.authentication import AppSettings, Database
from app.repositories.clinic_repository import clinic_for_user
from app.repositories.service_repository import list_services
from app.models import Appointment
from app.schemas.booking import AvailabilityQuery, BookingResponse, BookingSelection, Slot, VisitorBooking
from app.schemas.widget import WidgetBranding, WidgetMessage, WidgetMessageCreate
from app.services import booking_service, widget_service
from app.services.channel_messages import normalize_message
from app.services.receptionist_service import respond
from app.services.conversation_service import require_conversation
from app.services.contact_service import require_contact

router = APIRouter(prefix="/widget", tags=["website chat"])
COOKIE = "clinic_widget"
COOKIE_PATH = "/api/v1/widget"


def check_write(request: Request, settings: AppSettings, operation: str, limit: int) -> None:
    if (
        request.headers.get("origin") != settings.auth_browser_origin
        or request.headers.get("x-widget-request") != "1"
    ):
        raise HTTPException(403, detail="Website origin verification failed")
    address = request.client.host if request.client else "unknown"
    request.app.state.auth_limits.check(
        (operation, address), limit, detail="Too many chat requests. Please wait and try again.",
    )


@router.get("/branding", response_model=WidgetBranding)
def branding(db: Database, settings: AppSettings):
    clinic = widget_service.installation_clinic(db)
    return WidgetBranding(
        clinic_name=clinic.name, assistant_name=settings.widget_assistant_name,
        welcome=settings.widget_welcome, color=settings.widget_color,
        position=settings.widget_position, logo_path=settings.widget_logo_path,
    )


@router.post("/session", response_model=list[WidgetMessage])
def session(request: Request, response: Response, db: Database, settings: AppSettings):
    check_write(request, settings, "widget-resume-ip", 120)
    clinic_id = widget_service.installation_clinic(db).id
    visitor = widget_service.find_session(db, request.cookies.get(COOKIE), clinic_id)
    if visitor is not None:
        return widget_service.chat_history(db, visitor.conversation_id)
    address = request.client.host if request.client else "unknown"
    request.app.state.auth_limits.check(
        ("widget-create-ip", address), 12, detail="Too many new chats. Please wait and try again.",
    )
    token = widget_service.start_session(db, clinic_id)
    response.set_cookie(
        COOKIE, token, max_age=int(widget_service.SESSION_TTL.total_seconds()),
        httponly=True, secure=settings.auth_browser_origin.startswith("https://"),
        samesite="strict", path=COOKIE_PATH,
    )
    return []


@router.get("/messages", response_model=list[WidgetMessage])
def history(request: Request, db: Database):
    clinic_id = widget_service.installation_clinic(db).id
    visitor = widget_service.require_session(db, request.cookies.get(COOKIE), clinic_id)
    return widget_service.chat_history(db, visitor.conversation_id)


@router.post("/messages", response_model=list[WidgetMessage])
def send(payload: WidgetMessageCreate, request: Request, db: Database, settings: AppSettings):
    check_write(request, settings, "widget-message-ip", 120)
    clinic_id = widget_service.installation_clinic(db).id
    visitor = widget_service.require_session(db, request.cookies.get(COOKIE), clinic_id)
    request.app.state.auth_limits.check(
        ("widget-message-session", str(visitor.id)), 15, detail="You’re sending messages too quickly.",
    )
    conversation_id = visitor.conversation_id
    incoming = normalize_message("website", conversation_id, payload)
    respond(db, clinic_id, incoming.turn, settings, website_booking=True)
    return widget_service.chat_history(db, conversation_id)


@router.post("/session/end", status_code=204)
def end(request: Request, response: Response, db: Database, settings: AppSettings):
    check_write(request, settings, "widget-end-ip", 30)
    clinic_id = widget_service.installation_clinic(db).id
    visitor = widget_service.find_session(db, request.cookies.get(COOKIE), clinic_id)
    if visitor is not None:
        widget_service.end_session(db, clinic_id, visitor)
    response.delete_cookie(COOKIE, path=COOKIE_PATH, httponly=True, samesite="strict",
                           secure=settings.auth_browser_origin.startswith("https://"))


def _visitor_booking_scope(db, request):
    clinic_id = widget_service.installation_clinic(db).id
    visitor = widget_service.require_session(db, request.cookies.get(COOKIE), clinic_id)
    conversation = require_conversation(db, clinic_id, visitor.conversation_id)
    return clinic_id, conversation.contact_id


@router.get("/booking/services")
def booking_services(request: Request, db: Database):
    clinic_id, _ = _visitor_booking_scope(db, request)
    return {
        "timezone": clinic_for_user(db, clinic_id).timezone,
        "services": [{"id": row.id, "name": row.name} for row in list_services(db, clinic_id, False)],
    }


@router.get("/booking/slots", response_model=list[Slot])
def booking_slots(query: Annotated[AvailabilityQuery, Query()], request: Request, db: Database, settings: AppSettings):
    clinic_id, contact_id = _visitor_booking_scope(db, request)
    address = request.client.host if request.client else "unknown"
    request.app.state.auth_limits.check(("widget-slots-ip", address), 120)
    return booking_service.availability(db, clinic_id, settings, query, contact_id=contact_id)


@router.post("/booking/appointments", response_model=BookingResponse, status_code=201)
def book(payload: VisitorBooking, request: Request, db: Database, settings: AppSettings):
    check_write(request, settings, "widget-book-ip", 30)
    clinic_id, contact_id = _visitor_booking_scope(db, request)
    row = booking_service.change_booking(db, clinic_id, settings, contact_id, payload)
    contact = require_contact(db, clinic_id, contact_id)
    contact.display_name, contact.email = payload.display_name, payload.email.lower()
    db.commit()
    return row


@router.get("/booking/appointments/{appointment_id}", response_model=BookingResponse)
def view_appointment(appointment_id: UUID, request: Request, db: Database):
    clinic_id, contact_id = _visitor_booking_scope(db, request)
    return booking_service.appointment(db, clinic_id, appointment_id, contact_id)


@router.get("/booking/appointments", response_model=list[BookingResponse])
def visitor_appointments(request: Request, db: Database):
    _, contact_id = _visitor_booking_scope(db, request)
    return list(db.scalars(select(Appointment).where(Appointment.contact_id == contact_id)
                           .order_by(Appointment.starts_at.desc(), Appointment.id).limit(50)))


@router.post("/booking/appointments/{appointment_id}/cancel", response_model=BookingResponse)
def cancel_appointment(appointment_id: UUID, request: Request, db: Database, settings: AppSettings):
    check_write(request, settings, "widget-cancel-ip", 30)
    clinic_id, contact_id = _visitor_booking_scope(db, request)
    row = booking_service.cancel_booking(db, clinic_id, appointment_id, contact_id)
    db.commit()
    return row


@router.post("/booking/appointments/{appointment_id}/reschedule", response_model=BookingResponse)
def reschedule_appointment(appointment_id: UUID, payload: BookingSelection, request: Request,
                           db: Database, settings: AppSettings):
    check_write(request, settings, "widget-reschedule-ip", 30)
    clinic_id, contact_id = _visitor_booking_scope(db, request)
    row = booking_service.change_booking(db, clinic_id, settings, contact_id, payload, appointment_id)
    db.commit()
    return row
