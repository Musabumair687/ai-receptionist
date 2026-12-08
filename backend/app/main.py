import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.v1.router import router
from .core.auth_limits import AuthLimits
from .core.config import Settings
from .core.logging import configure_logging
from .database.session import database_sessions

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is None:
        settings = Settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        configure_logging(settings.log_level)
        logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
        database_url = settings.database_url
        connection_url = database_url.get_secret_value() if database_url else None
        with database_sessions(connection_url) as factory:
            yield {"db_session_factory": factory}

    application = FastAPI(title=settings.app_name, lifespan=lifespan)
    application.state.settings = settings
    application.state.auth_limits = AuthLimits()

    @application.middleware("http")
    async def private_api_cache_control(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/v1/") and request.url.path != "/api/v1/health":
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Validation errors may otherwise echo raw credentials and activation tokens.
        return JSONResponse(status_code=422, content={"detail": [
            {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
            for error in exc.errors()
        ]})

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET"],
    )
    application.include_router(router)
    return application


app = create_app()
