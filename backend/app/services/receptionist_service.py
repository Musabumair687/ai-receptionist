import asyncio
import json
from datetime import datetime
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


def _retrieve(settings, clinic_id, query):
    if not settings.gemini_api_key or len(query.encode("utf-8")) > 1800:
        return []
    try:
        from chromadb.errors import ChromaError
    except ImportError:
        return []
    store = KnowledgeStorage(BACKEND / ".knowledge", clinic_id)

    async def embed_and_search():
        async with httpx.AsyncClient(follow_redirects=False) as client:
            provider = GeminiEmbeddings(
                client, settings.gemini_api_key.get_secret_value(),
                timeout=settings.receptionist_timeout, attempts=settings.receptionist_attempts,
            )
            fingerprint = store.active_fingerprint()
            metadata = {}
            if clinic_id == DEMO_CLINIC_ID:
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
            return [hit for hit in hits if clinic_id == DEMO_CLINIC_ID or hit.get("synthetic") is False]

    try:
        return asyncio.run(embed_and_search())
    except (ChromaError, EmbeddingError, OSError, ValueError, KeyError):
        return []


def respond(db, clinic_id, request, settings):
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
    services = tuple(
        ListedService(row.name, row.price_minor_units)
        for row in list_services(db, clinic_id, include_inactive=False)
    )
    clinic = db.get(Clinic, clinic_id)
    currency = clinic.currency
    facts = {}
    if clinic.phone_e164:
        facts[r"\b(phone|telephone)\b"] = f"The clinic’s phone number is {clinic.phone_e164}."
    if clinic.address:
        facts[r"\b(address|location|where are you)\b"] = f"The clinic’s address is {clinic.address}."
    historical_promotions = ()
    active_promotions = ()
    if clinic_id == DEMO_CLINIC_ID:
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
    db.rollback()

    with httpx.Client(follow_redirects=False) as client:
        model = ReceptionistModel(client, settings)
        graph = build_receptionist_graph(
            services, currency, model.choose, lambda q: _retrieve(settings, clinic_id, q),
            facts, historical_promotions, active_promotions,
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
