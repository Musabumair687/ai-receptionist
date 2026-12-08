from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuthRefreshToken, AuthSession, User


def lock_token_session(db: Session, digest: str):
    reference = db.execute(
        select(AuthSession.id, AuthSession.user_id)
        .join(AuthRefreshToken, AuthRefreshToken.session_id == AuthSession.id)
        .where(AuthRefreshToken.digest == digest)
    ).one_or_none()
    if reference is None:
        return None

    # Account changes use the same user-before-session lock order.
    user = db.get(User, reference.user_id, with_for_update=True)
    session = db.get(AuthSession, reference.id, with_for_update=True)
    token = db.scalar(select(AuthRefreshToken).where(AuthRefreshToken.digest == digest))
    if user is None or session is None or token is None:
        return None
    return user, session, token


def revoke_user_sessions(db: Session, user: User, now) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
