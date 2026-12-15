from fastapi import APIRouter

from .endpoints import auth, bookings, clinics, contacts, conversations, leads, messages, services, users, widget

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(clinics.router)
router.include_router(services.router)
router.include_router(users.router)
router.include_router(contacts.router)
router.include_router(conversations.router)
router.include_router(messages.router)
router.include_router(leads.router)
router.include_router(widget.router)
router.include_router(bookings.router)


@router.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
