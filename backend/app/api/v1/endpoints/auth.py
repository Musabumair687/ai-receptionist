from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Request, Response

from app.dependencies.authentication import AppSettings, CurrentUser, Database, verify_browser
from app.schemas.auth import ActivationRequest, LoginRequest, TokenResponse
from app.schemas.user import UserResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
_BROWSER = [Depends(verify_browser)]
_COOKIE = "receptionist_refresh"
_COOKIE_PATH = "/api/v1/auth"


def _cookie_options(settings: AppSettings):
    return {
        "path": _COOKIE_PATH,
        "httponly": True,
        "secure": urlsplit(settings.auth_browser_origin).scheme == "https",
        "samesite": "lax",
    }


def _respond(result, response: Response, settings: AppSettings) -> TokenResponse:
    response.set_cookie(
        _COOKIE, result.refresh_token, max_age=result.cookie_seconds, **_cookie_options(settings)
    )
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(access_token=result.access_token, user=UserResponse.model_validate(result.user))


@router.post("/login", dependencies=_BROWSER)
def login(
    payload: LoginRequest, request: Request, response: Response, db: Database, settings: AppSettings
) -> TokenResponse:
    limits = request.app.state.auth_limits
    limits.check(("login-ip", request.client.host if request.client else "unknown"), 60)
    limits.check(("login-email", payload.email.lower()), 8)
    return _respond(
        auth_service.login(db, settings, payload.email, payload.password.get_secret_value()),
        response, settings,
    )


@router.post("/activate", status_code=204, dependencies=_BROWSER)
def activate(payload: ActivationRequest, request: Request, db: Database) -> None:
    request.app.state.auth_limits.check(
        ("activate-ip", request.client.host if request.client else "unknown"), 20
    )
    auth_service.activate(db, payload.token, payload.password.get_secret_value())


@router.post("/refresh", dependencies=_BROWSER)
def refresh(request: Request, response: Response, db: Database, settings: AppSettings) -> TokenResponse:
    token = request.cookies.get(_COOKIE)
    if not token or len(token) != 43:
        raise auth_service.unauthorized()
    return _respond(auth_service.rotate(db, settings, token), response, settings)


@router.post("/logout", status_code=204, dependencies=_BROWSER)
def logout(request: Request, response: Response, db: Database, settings: AppSettings) -> None:
    token = request.cookies.get(_COOKIE)
    if token and len(token) == 43:
        auth_service.logout(db, token)
    response.delete_cookie(_COOKIE, **_cookie_options(settings))
    response.headers["Cache-Control"] = "no-store"


@router.get("/me")
def me(user: CurrentUser, response: Response) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return UserResponse.model_validate(user)
