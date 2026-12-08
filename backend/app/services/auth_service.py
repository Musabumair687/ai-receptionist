from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import Settings
from app.models import AuthRefreshToken, AuthSession, User
from app.repositories.auth_repository import lock_token_session


@dataclass(frozen=True)
class IssuedSession:
    user: User
    access_token: str
    refresh_token: str
    cookie_seconds: int


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401, detail="Invalid credentials or session",
        headers={"WWW-Authenticate": "Bearer"},
    )


def session_is_active(session: AuthSession, user: User, now: datetime) -> bool:
    return (
        user.archived_at is None and user.password_hash is not None
        and session.revoked_at is None and now < session.expires_at
        and now < session.last_refreshed_at + security.IDLE_LIFETIME
    )


def _issue(db: Session, settings: Settings, user: User, session: AuthSession, now: datetime):
    token = security.new_opaque_token()
    db.add(AuthRefreshToken(session_id=session.id, digest=security.token_digest(token)))
    access_token = security.issue_access_token(settings, user.id, session.id, now)
    deadline = min(session.expires_at, now + security.IDLE_LIFETIME)
    db.commit()
    return IssuedSession(user, access_token, token, max(0, int((deadline - now).total_seconds())))


def login(db: Session, settings: Settings, email: str, password: str) -> IssuedSession:
    security.signing_key(settings)
    user = db.scalar(select(User).where(User.email == email.lower()))
    candidate = user.password_hash if user and user.archived_at is None else None
    if not security.verify_password(password, candidate) or user is None or candidate is None:
        raise unauthorized()

    # Verify the credential is still current after taking the lock.
    user = db.get(User, user.id, with_for_update=True, populate_existing=True)
    if user is None or user.archived_at is not None or user.password_hash != candidate:
        raise unauthorized()
    if security.needs_password_rehash(candidate):
        user.password_hash = security.hash_password(password)

    now = datetime.now(UTC)
    session = AuthSession(
        user_id=user.id, created_at=now, last_refreshed_at=now,
        expires_at=now + security.SESSION_LIFETIME,
    )
    db.add(session)
    db.flush()
    return _issue(db, settings, user, session, now)


def rotate(db: Session, settings: Settings, token: str) -> IssuedSession:
    security.signing_key(settings)
    found = lock_token_session(db, security.token_digest(token))
    if found is None:
        raise unauthorized()
    user, session, previous = found
    now = datetime.now(UTC)
    if not session_is_active(session, user, now):
        raise unauthorized()
    if previous.consumed_at is not None:
        session.revoked_at = now
        db.commit()
        raise unauthorized()
    previous.consumed_at = now
    session.last_refreshed_at = now
    db.flush()
    return _issue(db, settings, user, session, now)


def logout(db: Session, token: str) -> None:
    found = lock_token_session(db, security.token_digest(token))
    if found is not None:
        _, session, _ = found
        if session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
            db.commit()


def activate(db: Session, token: str, password: str) -> None:
    user = db.scalar(
        select(User).where(User.activation_token_digest == security.token_digest(token))
        .with_for_update()
    )
    now = datetime.now(UTC)
    if (
        user is None or user.archived_at is not None or user.activation_expires_at is None
        or now >= user.activation_expires_at
    ):
        raise unauthorized()
    user.password_hash = security.hash_password(password)
    user.activation_token_digest = None
    user.activation_expires_at = None
    db.commit()
