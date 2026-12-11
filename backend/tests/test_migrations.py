from unittest import TestCase

from alembic import command
from sqlalchemy import CheckConstraint, create_engine, inspect
from sqlalchemy import text

from app.database.base import Base

from database_test_support import isolated_postgres, migration_config


class MigrationTests(TestCase):
    def test_phase_four_migration_preserves_legacy_status(self):
        with isolated_postgres() as url:
            engine = create_engine(url)
            self.addCleanup(engine.dispose)
            with engine.connect() as connection:
                config = migration_config(connection)
                command.upgrade(config, "0002")
                clinic_id = connection.scalar(text(
                    "INSERT INTO clinics (name, currency) VALUES ('Legacy', 'USD') RETURNING id"
                ))
                contact_id = connection.scalar(
                    text("INSERT INTO contacts (clinic_id) VALUES (:clinic) RETURNING id"),
                    {"clinic": clinic_id},
                )
                connection.execute(
                    text("INSERT INTO leads (contact_id, source, summary, status) "
                         "VALUES (:contact, 'manual', 'Legacy lead', 'closed')"),
                    {"contact": contact_id},
                )
                connection.commit()
                command.upgrade(config, "head")
                self.assertEqual(connection.scalar(text("SELECT status FROM leads")), "closed")
                connection.execute(text("UPDATE leads SET status = 'lost'"))
                connection.commit()
                with self.assertRaisesRegex(RuntimeError, "Resolve contacted and lost"):
                    command.downgrade(config, "0002")
                self.assertEqual(connection.scalar(text("SELECT status FROM leads")), "lost")

    def test_upgrade_preserves_phase_two_rows(self):
        with isolated_postgres() as url:
            engine = create_engine(url)
            try:
                with engine.connect() as connection:
                    config = migration_config(connection)
                    command.upgrade(config, "0001")
                    clinic_id = connection.scalar(text(
                        "INSERT INTO clinics (name, currency) VALUES ('Legacy', 'GBP') RETURNING id"
                    ))
                    connection.execute(
                        text("INSERT INTO users (clinic_id, display_name, email, role) "
                             "VALUES (:clinic_id, 'Legacy Owner', 'legacy@example.com', 'owner')"),
                        {"clinic_id": clinic_id},
                    )
                    connection.commit()
                    command.upgrade(config, "head")
                    self.assertEqual(
                        connection.execute(text("SELECT email, password_hash FROM users")).one(),
                        ("legacy@example.com", None),
                    )
                    self.assertEqual(connection.scalar(text("SELECT business_hours FROM clinics")), {})
                    connection.rollback()
                    command.downgrade(config, "0001")
                    self.assertEqual(connection.scalar(text("SELECT name FROM clinics")), "Legacy")
            finally:
                engine.dispose()

    def test_upgrade_downgrade_and_upgrade_again(self):
        with isolated_postgres() as url:
            engine = create_engine(url)
            try:
                with engine.connect() as connection:
                    config = migration_config(connection)
                    self.assertEqual(inspect(connection).get_table_names(), [])
                    connection.rollback()
                    command.upgrade(config, "head")
                    self.assert_schema(connection)
                    connection.rollback()
                    command.check(config)
                    connection.rollback()

                    command.downgrade(config, "base")
                    self.assertEqual(set(inspect(connection).get_table_names()), {"alembic_version"})
                    connection.rollback()

                    command.upgrade(config, "head")
                    self.assert_schema(connection)
                    connection.rollback()
                    command.check(config)
            finally:
                engine.dispose()

    def assert_schema(self, connection):
        inspector = inspect(connection)
        self.assertEqual(set(inspector.get_table_names()), set(Base.metadata.tables) | {"alembic_version"})
        for table in Base.metadata.tables.values():
            with self.subTest(table=table.name):
                checks = {
                    constraint.name for constraint in table.constraints
                    if isinstance(constraint, CheckConstraint)
                }
                self.assertEqual(
                    {item["name"] for item in inspector.get_check_constraints(table.name)}, checks
                )
                indexes = inspector.get_indexes(table.name)
                self.assertEqual(
                    {item["name"] for item in indexes if not item.get("duplicates_constraint")},
                    {index.name for index in table.indexes},
                )
