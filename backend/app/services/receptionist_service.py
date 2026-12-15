import asyncio
import json
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import func, select

from app.core.exceptions import conflict
from app.knowledge.__main__ import BACKEND, CORPUS, DEMO_CLINIC_ID
from app.knowledge.embeddings import EmbeddingError, GeminiEmbeddings
from app.knowledge.ingestion import prepare_demo, promotion_records
from app.knowledge.storage import KnowledgeStorage
from app.models import Clinic, Message
from app.repositories.service_repository import list_services
from app.schemas.receptionist import ReceptionistResponse, TranscriptTurn
from app.schemas.booking import AvailabilityQuery

from . import booking_service
from .contact_service import require_active_contact
from .conversation_service import lock_conversation, require_conversation
from .receptionist_graph import ListedService, build_receptionist_graph
from .receptionist_llm import ReceptionistModel


def _history(db, conversation_id):
    return db.scalars(select(Message).where(
        Message.conversation_id == conversation_id,
        Message.author_kind.in_(("contact", "staff", "assistant")),
    ).order_by(Message.created_at.desc(), Message.id.desc()).limit(12)).all()


def _replay(db, request, incoming_id, assistant_id, receipt_id):
    receipt = db.get(Message, receipt_id)
    if receipt is None:
        return None
    incoming = db.get(Message, incoming_id)
    if (
        receipt.conversation_id != request.conversation_id or incoming is None
        or incoming.conversation_id != request.conversation_id or incoming.content != request.message
    ):
        raise conflict("request_id_reused", "This request ID was used for a different message")
    assistant = db.get(Message, assistant_id)
    return ReceptionistResponse.model_validate({**json.loads(receipt.content), "message": assistant.content})


def _uses_aurelia_demo(settings, clinic_id):
    return clinic_id == DEMO_CLINIC_ID or (
        settings.app_env == "development"
        and settings.auth_browser_origin in {"http://localhost:3000", "http://127.0.0.1:3000"}
        and clinic_id == settings.receptionist_local_demo_clinic_id
    )


def _retrieve(settings, clinic_id, query):
    if not settings.gemini_api_key or len(query.encode("utf-8")) > 1800:
        return []
    try:
        from chromadb.errors import ChromaError
    except ImportError:
        return []
    index_clinic_id = DEMO_CLINIC_ID if _uses_aurelia_demo(settings, clinic_id) else clinic_id
    store = KnowledgeStorage(BACKEND / ".knowledge", index_clinic_id)

    async def embed_and_search():
        async with httpx.AsyncClient(follow_redirects=False) as client:
            provider = GeminiEmbeddings(
                client, settings.gemini_api_key.get_secret_value(),
                timeout=settings.receptionist_timeout, attempts=settings.receptionist_attempts,
            )
            fingerprint = store.active_fingerprint()
            metadata = {}
            if index_clinic_id == DEMO_CLINIC_ID:
                chunks, _ = prepare_demo(CORPUS)
                if fingerprint != store.fingerprint(chunks, provider.model, provider.dimensions):
                    return []
                metadata = {chunk.id: chunk for chunk in chunks}
            [vector] = await provider.embed([query], "RETRIEVAL_QUERY")
            hits = store.search(query, vector, fingerprint=fingerprint)
            for hit in hits:
                chunk = metadata.get(hit["id"])
                if chunk is not None:
                    hit.update(
                        requires_practitioner_review=chunk.requires_practitioner_review,
                        clinically_sensitive=chunk.clinically_sensitive,
                        approval_status=chunk.approval_status,
                    )
            return [hit for hit in hits if index_clinic_id == DEMO_CLINIC_ID or hit.get("synthetic") is False]

    try:
        return asyncio.run(embed_and_search())
    except (ChromaError, EmbeddingError, OSError, ValueError, KeyError):
        return []


def _booking_reply(db, clinic_id, settings, contact_id, timezone, catalog, question, history):
    if re.search(r"^\s*(?:please\s+)?(?:cancel|reschedule)\s+my\b", question, re.I):
        return "Open Appointments in this chat to select the booking you want to change."
    local = datetime.now(ZoneInfo(timezone)).date()
    match = re.search(r"\b(\d{4}-\d{2}-\d{2}|today|tomor+ow|(?:next )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b",
                      question, re.I)
    if not match:
        return "Which day would you like? You can also use Appointments to choose a treatment and date."
    value = match[1].lower()
    if value in ("today", "tomorrow"):
        day = local + timedelta(days=int(value == "tomorrow"))
    elif value[0].isdigit():
        try:
            day = date.fromisoformat(value)
        except ValueError:
            return "Please enter a valid date in Appointments."
    else:
        weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
        target = weekdays.index(value.removeprefix("next "))
        day = local + timedelta(days=(target - local.weekday()) % 7 or 7)
    candidates = [question]
    if re.fullmatch(r"\s*" + re.escape(match[1]) + r"[?.! ]*", question, re.I):
        candidates.extend(turn.content for turn in reversed(history[-4:]) if turn.author_kind == "contact")
    service_id = None
    for text in candidates:
        matches = [(name, key) for key, name in catalog if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I)]
        if len(matches) == 1:
            service_id = matches[0][1]
            break
        if matches:
            break
    if service_id is None:
        return "Which treatment would you like to book? You can select it in Appointments."
    from fastapi import HTTPException

    try:
        slots = booking_service.availability(db, clinic_id, settings, AvailabilityQuery(service_id=service_id, day=day),
                                             contact_id=contact_id)
    except HTTPException as error:
        if isinstance(error.detail, dict) and error.detail.get("code") == "deposit_required":
            return "This treatment needs a deposit. The clinic team can help arrange your booking."
        return "I couldn’t check that slot. Please try another treatment or contact the clinic."
    finally:
        db.rollback()
    if not slots:
        return "There are no available slots for that treatment on that date. Try another date in Appointments."
    times = ", ".join(slot.starts_at.strftime("%H:%M") + " with " + slot.practitioner_name for slot in slots[:3])
    return f"Available on {day.isoformat()} (clinic time): {times}. Open Appointments to choose and confirm a slot."


def respond(db, clinic_id, request, settings, *, website_booking=False):
    conversation_id = request.conversation_id
    require_conversation(db, clinic_id, conversation_id)
    base = f"ai-receptionist/{clinic_id}/{conversation_id}/{request.request_id}"
    incoming_id = uuid5(NAMESPACE_URL, base + "/contact")
    assistant_id = uuid5(NAMESPACE_URL, base + "/assistant")
    receipt_id = uuid5(NAMESPACE_URL, base + "/receipt")
    if (replay := _replay(db, request, incoming_id, assistant_id, receipt_id)) is not None:
        return replay
    contact, conversation = lock_conversation(db, clinic_id, conversation_id)
    require_active_contact(contact)
    if conversation.closed_at is not None:
        raise conflict("conversation_closed", "Reopen this conversation before adding messages")
    if (replay := _replay(db, request, incoming_id, assistant_id, receipt_id)) is not None:
        return replay
    history = _history(db, conversation_id)
    latest = history[0].id if history else None
    transcript = tuple(TranscriptTurn(row.author_kind, row.content[:1500]) for row in reversed(history))
    clinic = db.get(Clinic, clinic_id)
    currency = clinic.currency
    timezone = clinic.timezone
    contact_id = contact.id
    facts = {}
    if clinic.phone_e164:
        facts[r"\b(phone|telephone)\b"] = f"The clinic’s phone number is {clinic.phone_e164}."
    if clinic.address:
        facts[r"\b(address|location|where are you)\b"] = f"The clinic’s address is {clinic.address}."
    historical_promotions = ()
    active_promotions = ()
    starting_prices = {}
    if _uses_aurelia_demo(settings, clinic_id):
        profile = json.loads((CORPUS / "clinic/clinic_profile.json").read_text(encoding="utf-8"))
        practitioners = json.loads((CORPUS / "clinic/practitioners.json").read_text(encoding="utf-8"))
        owner = next(
            (entry["display_name"] for entry in practitioners["practitioners"]
             if entry["practitioner_id"] == profile["owner_practitioner_id"]),
            None,
        )
        if owner:
            facts[r"\b(?:who.*\bowner|who owns|who.*\bfounded|clinic owner)\b"] = (
                f"{owner} is the owner of Aurelia in this fictional demo."
            )
        lead = next((person["display_name"] for person in practitioners["practitioners"]
                     if "lead aesthetic practitioner" in person["role"].casefold()), None)
        if lead:
            facts[r"\bwho\b.*\blead (?:aesthetic )?practitioner\b"] = (
                f"{lead} is the lead aesthetic practitioner at Aurelia in this fictional demo."
            )
        if currency == "GBP":
            catalog = json.loads((CORPUS / "services/services.json").read_text(encoding="utf-8"), parse_float=Decimal)
            starting_prices = {
                entry["name"]: int(entry["price_gbp"] * 100)
                for entry in catalog["services"] if entry["price_type"] == "from"
            }
        today = datetime.now(ZoneInfo(clinic.timezone)).date()
        historical_promotions = tuple(
            f"{item['name']} expired on {item['end_date']}."
            for item in promotion_records(CORPUS, as_of=today, history=True)
            if item.get("synthetic") is True
        )
        active_promotions = tuple(
            f"{item['name']} runs through {item['end_date']}. Eligibility and availability apply."
            for item in promotion_records(CORPUS, as_of=today)
            if item.get("synthetic") is True
        )
    catalog_rows = list_services(db, clinic_id, include_inactive=False)
    catalog = tuple((row.id, row.name) for row in catalog_rows)
    services = tuple(
        ListedService(
            row.name, row.price_minor_units if row.price_minor_units is not None else starting_prices.get(row.name),
            starting_price=row.price_minor_units is None and row.name in starting_prices,
        )
        for row in catalog_rows
    )
    db.rollback()

    with httpx.Client(follow_redirects=False) as client:
        model = ReceptionistModel(client, settings)
        graph = build_receptionist_graph(
            services, currency, model.choose, lambda q: _retrieve(settings, clinic_id, q),
            facts, historical_promotions, active_promotions,
            booking_help=(lambda question, history: _booking_reply(
                db, clinic_id, settings, contact_id, timezone, catalog, question, history,
            )) if website_booking else None,
        )
        result = graph.invoke({"clinic_id": clinic_id, "request": request, "history": transcript})["response"]

    contact, conversation = lock_conversation(db, clinic_id, conversation_id)
    if (replay := _replay(db, request, incoming_id, assistant_id, receipt_id)) is not None:
        return replay
    require_active_contact(contact)
    if conversation.closed_at is not None:
        raise conflict("conversation_closed", "Reopen this conversation before adding messages")
    history = _history(db, conversation_id)
    if latest != (history[0].id if history else None):
        raise conflict("conversation_changed", "The conversation changed. Retry this message.")
    for identifier, author, content in (
        (incoming_id, "contact", request.message),
        (assistant_id, "assistant", result.message),
        (receipt_id, "system", result.model_dump_json(exclude={"message"})),
    ):
        message = Message(id=identifier, conversation_id=conversation_id, author_kind=author, content=content)
        message.created_at = message.updated_at = db.scalar(func.clock_timestamp())
        db.add(message)
    db.commit()
    return result
