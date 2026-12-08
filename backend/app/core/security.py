from datetime import timedelta
from functools import lru_cache
from hashlib import sha256
from secrets import token_urlsafe
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException

from .config import Settings

ACCESS_LIFETIME = timedelta(minutes=10)
IDLE_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=30)
ACTIVATION_LIFETIME = timedelta(hours=24)

_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password(token_urlsafe(32))


def verify_password(password: str, stored_hash: str | None) -> bool:
    try:
        valid = _hasher.verify(stored_hash or _dummy_hash(), password)
    except (VerificationError, InvalidHashError):
        return False
    return valid and stored_hash is not None


def needs_password_rehash(stored_hash: str) -> bool:
    return _hasher.check_needs_rehash(stored_hash)


def new_opaque_token() -> str:
    return token_urlsafe(32)


def token_digest(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def signing_key(settings: Settings) -> str:
    secret = settings.auth_signing_key
    if secret is None or len(secret.get_secret_value().encode("utf-8")) < 32:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    return secret.get_secret_value()


def issue_access_token(settings: Settings, user_id: UUID, session_id: UUID, now) -> str:
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "iss": settings.auth_browser_origin,
            "aud": "ai-receptionist-api",
            "iat": now,
            "exp": now + ACCESS_LIFETIME,
        },
        signing_key(settings),
        algorithm="HS256",
    )


def read_access_token(settings: Settings, token: str) -> tuple[UUID, UUID]:
    try:
        claims = jwt.decode(
            token, signing_key(settings), algorithms=["HS256"],
            issuer=settings.auth_browser_origin, audience="ai-receptionist-api",
            options={"require": ["sub", "sid", "iss", "aud", "iat", "exp"]},
        )
        return UUID(claims["sub"]), UUID(claims["sid"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError, AttributeError):
        raise HTTPException(
            status_code=401, detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
