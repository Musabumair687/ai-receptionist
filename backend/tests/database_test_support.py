import os
from contextlib import contextmanager
from pathlib import Path
from unittest import SkipTest
from uuid import uuid4

from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from app.database.session import parse_database_url


@contextmanager
def isolated_postgres():
    raw_url = os.environ.get("TEST_DATABASE_URL")
    if not raw_url:
        raise SkipTest("Set TEST_DATABASE_URL to a disposable PostgreSQL database")

    url = parse_database_url(raw_url)
    schema = f"test_{uuid4().hex}"
    admin = create_engine(url)
    try:
        with admin.begin() as connection:
            connection.execute(CreateSchema(schema))

        options = url.query.get("options", "")
        scoped_url = url.update_query_dict({"options": f"{options} -csearch_path={schema}".strip()})
        try:
            yield scoped_url
        finally:
            with admin.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        admin.dispose()


def migration_config(connection):
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    config.attributes["connection"] = connection
    return config
