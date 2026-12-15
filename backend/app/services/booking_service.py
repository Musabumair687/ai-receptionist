from datetime import UTC, date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import jwt
from sqlalchemy import delete, func, or_, select

from app.core.exceptions import conflict, missing
from app.core.security import signing_key
from app.models import Appointment, Contact, Practitioner, PractitionerService
from app.repositories.clinic_repository import clinic_for_user
from app.repositories.service_repository import get_service, list_services
from app.schemas.booking import AvailabilityQuery, BookingRules, Slot, TimeOff
from app.schemas.settings import BusinessHours

from .contact_service import require_active_contact, require_contact

SLOT_AUDIENCE = "appointment-slot"
SLOT_TTL = timedelta(minutes=5)


def practitioner(db, clinic_id, practitioner_id):
    row = db.get(Practitioner, practitioner_id)
    if row is None or row.clinic_id != clinic_id:
        raise missing("Practitioner")
    return row


def save_practitioner(db, clinic_id, payload, practitioner_id=None):
    clinic_for_user(db, clinic_id, lock=True)
    if not payload.service_ids <= {row.id for row in list_services(db, clinic_id, True)}:
        raise missing("Service")
    row = Practitioner(clinic_id=clinic_id) if practitioner_id is None else practitioner(db, clinic_id, practitioner_id)
    row.name = payload.name
    row.profile = payload.profile
    row.working_hours = payload.working_hours.model_dump(mode="json")
    row.time_off = [period.model_dump(mode="json") for period in payload.time_off]
    row.archived_at = None if payload.active else datetime.now(UTC)
    db.add(row)
    db.flush()
    db.execute(delete(PractitionerService).where(PractitionerService.practitioner_id == row.id))
    db.add_all(PractitionerService(practitioner_id=row.id, service_id=key) for key in payload.service_ids)
    return row


def _wall(day, minutes, zone):
    naive = datetime.combine(day, datetime.min.time()) + timedelta(minutes=minutes)
    stamp = naive.replace(tzinfo=zone)
    if stamp.utcoffset() != stamp.replace(fold=1).utcoffset():
        return None
    return stamp.astimezone(UTC)


def _windows(hours, day, zone):
    name = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")[day.weekday()]
    for period in getattr(BusinessHours.model_validate(hours), name):
        opens, closes = (int(value[:2]) * 60 + int(value[3:]) for value in (period.opens_at, period.closes_at))
        start, end = _wall(day, opens, zone), _wall(day, closes, zone)
        if start is not None and end is not None:
            yield opens, closes, start, end


def _assignment(db, clinic_id, service_id, practitioner_id=None):
    statement = (
        select(Practitioner).join(PractitionerService)
        .where(Practitioner.clinic_id == clinic_id, Practitioner.archived_at.is_(None),
               PractitionerService.service_id == service_id)
    )
    if practitioner_id is not None:
        statement = statement.where(Practitioner.id == practitioner_id)
    return db.scalars(statement.order_by(Practitioner.id)).all()


def _occupied(db, clinic_id, ids, start, end, *, contact_id=None, excluding=None):
    reasons = [Appointment.practitioner_id.in_(ids), Appointment.practitioner_id.is_(None)]
    if contact_id is not None:
        reasons.append(Appointment.contact_id == contact_id)
    statement = (
        select(Appointment).join(Contact, Appointment.contact_id == Contact.id)
        .where(Contact.clinic_id == clinic_id, Appointment.status == "scheduled",
               Appointment.starts_at < end, func.coalesce(Appointment.reserved_until, Appointment.ends_at) > start,
               or_(*reasons))
    )
    if excluding is not None:
        statement = statement.where(Appointment.id != excluding)
    return db.scalars(statement).all()


def _bookable_service(db, clinic_id, service_id, rules):
    service = get_service(db, clinic_id, service_id, lock=True)
    if service is None or service.archived_at is not None:
        raise missing("Bookable service")
    if service_id in rules.deposit_required_service_ids:
        raise conflict("deposit_required", "The clinic team must arrange the required deposit before booking.")
    return service


def _slots(db, clinic, query, now, *, contact_id=None, excluding=None):
    rules = BookingRules.model_validate(clinic.booking_rules)
    zone = ZoneInfo(clinic.timezone)
    today = now.astimezone(zone).date()
    if not today <= query.day <= today + timedelta(days=rules.days_ahead):
        return
    service = _bookable_service(db, clinic.id, query.service_id, rules)
    duration = timedelta(minutes=service.duration_minutes)
    buffer = timedelta(minutes=rules.buffer_minutes)
    clinicians = _assignment(db, clinic.id, service.id, query.practitioner_id)
    clinic_windows = list(_windows(clinic.business_hours, query.day, zone))
    if not clinicians or not clinic_windows:
        return
    busy = _occupied(db, clinic.id, [p.id for p in clinicians], min(w[2] for w in clinic_windows),
                     max(w[3] for w in clinic_windows), contact_id=contact_id, excluding=excluding)
    for person in clinicians:
        leave = [TimeOff.model_validate(item) for item in person.time_off]
        blocked = [(item.starts_at, item.ends_at) for item in leave]
        blocked.extend((item.starts_at, item.reserved_until or item.ends_at) for item in busy
                       if item.practitioner_id in (None, person.id) or item.contact_id == contact_id)
        for opens, closes, window_start, window_end in _windows(person.working_hours, query.day, zone):
            for minute in range((opens + 14) // 15 * 15, closes, 15):
                starts = _wall(query.day, minute, zone)
                if starts is None or starts < max(window_start, now + timedelta(minutes=rules.advance_minutes)):
                    continue
                ends = starts + duration
                until = ends + buffer
                if until > window_end or not any(a <= starts and until <= b for _, _, a, b in clinic_windows):
                    continue
                if not any(a < until and starts < b for a, b in blocked):
                    yield person, starts, ends, until


def availability(db, clinic_id, settings, query, *, contact_id=None):
    clinic = clinic_for_user(db, clinic_id, lock=True)
    now = datetime.now(UTC)
    slots = sorted(_slots(db, clinic, query, now, contact_id=contact_id), key=lambda slot: (slot[1], slot[0].id))
    if not slots:
        return []
    key = signing_key(settings)
    zone = ZoneInfo(clinic.timezone)
    return [
        Slot(practitioner_id=p.id, practitioner_name=p.name, starts_at=start.astimezone(zone),
             ends_at=end.astimezone(zone), token=jwt.encode({
                 "aud": SLOT_AUDIENCE, "iss": settings.auth_browser_origin, "clinic": str(clinic_id),
                 "service": str(query.service_id), "practitioner": str(p.id), "start": start.isoformat(),
                 "exp": now + SLOT_TTL,
             }, key, algorithm="HS256"))
        for p, start, end, _ in slots[:100]
    ]


def appointment(db, clinic_id, appointment_id, contact_id=None):
    row = db.scalar(select(Appointment).join(Contact, Contact.id == Appointment.contact_id).where(
        Appointment.id == appointment_id, Contact.clinic_id == clinic_id,
    ).execution_options(populate_existing=True))
    if row is None or (contact_id is not None and row.contact_id != contact_id):
        raise missing("Appointment")
    return row


def change_booking(db, clinic_id, settings, contact_id, selection, appointment_id=None):
    clinic = clinic_for_user(db, clinic_id, lock=True)
    contact = require_contact(db, clinic_id, contact_id, lock=True)
    require_active_contact(contact)
    now = datetime.now(UTC)
    try:
        claims = jwt.decode(selection.token, signing_key(settings), algorithms=["HS256"], audience=SLOT_AUDIENCE,
                            issuer=settings.auth_browser_origin, options={"require": ["exp"], "verify_exp": False})
        if claims["clinic"] != str(clinic_id):
            raise ValueError
        start = datetime.fromisoformat(claims["start"]).astimezone(UTC)
        service_id, person_id = UUID(claims["service"]), UUID(claims["practitioner"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise conflict("invalid_slot", "Select a new appointment slot.") from None
    row = None
    if appointment_id is None:
        existing = db.scalar(select(Appointment).where(Appointment.request_id == selection.request_id))
        if existing is not None:
            if (existing.contact_id, existing.service_id, existing.practitioner_id, existing.starts_at) != (
                contact_id, service_id, person_id, start,
            ):
                raise conflict("booking_request_reused", "This request ID is already in use.")
            return existing
    else:
        row = appointment(db, clinic_id, appointment_id, contact_id)
        if row.status == "scheduled" and (row.starts_at, row.practitioner_id, row.service_id) == (start, person_id, service_id):
            return row
        _check_change(clinic, row, now)
        if row.service_id != service_id:
            raise conflict("different_service", "Select a slot for the appointment’s existing service.")
    if now.timestamp() >= claims["exp"]:
        raise conflict("slot_expired", "Select a fresh appointment slot.")
    query = AvailabilityQuery(day=start.astimezone(ZoneInfo(clinic.timezone)).date(),
                              service_id=service_id, practitioner_id=person_id)
    match = next((slot for slot in _slots(db, clinic, query, now, contact_id=contact_id, excluding=appointment_id)
                  if slot[1] == start), None)
    if match is None:
        raise conflict("slot_unavailable", "That time is no longer available.")
    if row is None:
        row = Appointment(contact_id=contact.id, service_id=service_id, request_id=selection.request_id)
    row.practitioner_id = person_id
    row.starts_at, row.ends_at, row.reserved_until = match[1:]
    db.add(row)
    db.flush()
    return row


def _check_change(clinic, row, now):
    notice = BookingRules.model_validate(clinic.booking_rules).cancellation_notice_hours
    if row.status != "scheduled" or row.starts_at <= now or row.starts_at < now + timedelta(hours=notice):
        raise conflict("change_not_available", "Contact the clinic to change this appointment.")


def cancel_booking(db, clinic_id, appointment_id, contact_id=None):
    clinic = clinic_for_user(db, clinic_id, lock=True)
    row = appointment(db, clinic_id, appointment_id, contact_id)
    if row.status != "cancelled":
        _check_change(clinic, row, datetime.now(UTC))
        row.status = "cancelled"
        db.flush()
    return row
