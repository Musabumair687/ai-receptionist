from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import read_access_token
from app.database.session import get_db
from app.models import AuthSession, User
from app.services.auth_service import session_is_active, unauthorized

Database = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


AppSettings = Annotated[Settings, Depends(get_settings)]


def verify_browser(request: Request, settings: AppSettings) -> None:
    if (
        request.headers.get("origin") != settings.auth_browser_origin
        or request.headers.get("x-csrf-protection") != "1"
    ):
        raise HTTPException(status_code=403, detail="Browser origin verification failed")


def get_current_user(
    db: Database,
    settings: AppSettings,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if not credentials:
        raise unauthorized()
    user_id, session_id = read_access_token(settings, credentials.credentials)
    session = db.get(AuthSession, session_id)
    user = db.get(User, user_id)
    if (
        session is None or user is None or session.user_id != user.id
        or not session_is_active(session, user, datetime.now(UTC))
    ):
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
