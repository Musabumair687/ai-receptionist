from fastapi import APIRouter

from .endpoints import auth, clinics, services, users

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(clinics.router)
router.include_router(services.router)
router.include_router(users.router)


@router.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
