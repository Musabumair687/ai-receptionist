from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Connection

import app.models  # Register all ORM tables.
from app.core.config import Settings
from app.database.base import Base
from app.database.session import parse_database_url

target_metadata = Base.metadata


def database_url():
    url = Settings().database_url
    if not url:
        if context.is_offline_mode():
            return "postgresql+psycopg://"
        raise RuntimeError("DATABASE_URL is required for online migrations")
    return parse_database_url(url.get_secret_value())


def run_online(connection: Connection) -> None:
    context.configure(
        connection=connection, target_metadata=target_metadata, compare_server_default=True
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(url=database_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_online(connection)
    else:
        engine = create_engine(database_url(), poolclass=pool.NullPool)
        try:
            with engine.connect() as connection:
                run_online(connection)
        finally:
            engine.dispose()
