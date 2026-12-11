from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException, Request, status
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session, sessionmaker


def parse_database_url(database_url: str) -> URL:
    try:
        url = make_url(database_url)
    except (ArgumentError, ValueError):
        raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL") from None
    if url.drivername != "postgresql+psycopg":
        raise ValueError("DATABASE_URL must use the postgresql+psycopg dialect")
    return url


@contextmanager
def database_sessions(database_url: str | None) -> Iterator[sessionmaker[Session] | None]:
    if database_url is None:
        yield None
        return

    engine = create_engine(parse_database_url(database_url), pool_pre_ping=True, hide_parameters=True)
    try:
        yield sessionmaker(bind=engine)
    finally:
        engine.dispose()


def get_db(request: Request) -> Iterator[Session]:
    session_factory = getattr(request.state, "db_session_factory", None)
    if session_factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not configured",
        )

    with session_factory() as session:
        yield session
