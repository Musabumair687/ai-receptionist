from datetime import UTC, datetime, timedelta
from unittest import TestCase

from alembic import command
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, configure_mappers

from app.database.base import Base
from app.models import (
    Appointment, Clinic, Contact, Conversation, KnowledgeSource, Lead, Message, Service, User,
)
from app.repositories.base import BaseRepository

from database_test_support import isolated_postgres, migration_config


class ModelRegistrationTests(TestCase):
    def test_all_application_tables_are_registered(self):
        configure_mappers()
        self.assertEqual(set(Base.metadata.tables), {
            "appointments", "clinics", "contacts", "conversations", "knowledge_sources",
            "leads", "messages", "services", "users",
            "auth_sessions", "auth_refresh_tokens", "widget_sessions", "practitioners", "practitioner_services",
        })
        self.assertTrue(all("tenant_id" not in table.c for table in Base.metadata.tables.values()))


class ModelDatabaseTests(TestCase):
    def setUp(self):
        url = self.enterContext(isolated_postgres())
        engine = create_engine(url)
        self.addCleanup(engine.dispose)
        with engine.connect() as connection:
            command.upgrade(migration_config(connection), "head")

        self.session = self.enterContext(Session(engine))
        self.clinic = Clinic(name="Test Clinic", currency="USD")
        self.contact = Contact(clinic=self.clinic, email="shared@example.test")
        self.other_contact = Contact(clinic=self.clinic, email="shared@example.test")
        self.service = Service(clinic=self.clinic, name="Consultation", duration_minutes=30)
        self.user = User(
            clinic=self.clinic, display_name="Staff", email="staff@example.test", role="staff"
        )
        self.conversation = Conversation(contact=self.contact, channel="web")
        self.session.add_all([
            self.clinic, self.contact, self.other_contact, self.service, self.user, self.conversation
        ])
        self.session.flush()

    def test_crud_and_relationships(self):
        start = datetime.now(UTC)
        appointment = Appointment(
            contact=self.contact, service=self.service, starts_at=start,
            ends_at=start + timedelta(minutes=30),
        )
        lead = Lead(
            contact=self.contact, conversation=self.conversation, service=self.service,
            source="web", summary="Requested a consultation",
        )
        message = Message(
            conversation=self.conversation, author_user=self.user, author_kind="staff",
            content="We have an opening", delivery_status="sent",
        )
        source = KnowledgeSource(
            clinic=self.clinic, title="Clinic hours", source_type="inline",
            inline_text="Weekdays",
        )
        repository = BaseRepository(self.session, Lead)
        repository.add(lead)
        self.session.add_all([appointment, message, source])
        self.session.commit()
        self.session.expire_all()

        self.assertEqual(appointment.status, "scheduled")
        self.assertEqual(appointment.service, self.service)
        self.assertEqual(repository.get(lead.id).conversation, self.conversation)
        self.assertEqual(lead.contact, self.contact)
        self.assertEqual(lead.status, "new")
        self.assertEqual(message.direction, "outbound")
        self.assertEqual(message.author_user, self.user)
        self.assertEqual(self.conversation.status, "open")
        self.assertEqual(source.status, "active")

        message.delivery_status = "delivered"
        self.session.delete(source)
        source_id = source.id
        self.session.commit()
        self.assertEqual(message.delivery_status, "delivered")
        self.assertIsNone(self.session.get(KnowledgeSource, source_id))

    def test_constraint_violations_and_history_preservation(self):
        start = datetime.now(UTC)
        locator = "https://example.test/hours"
        self.session.add(
            KnowledgeSource(clinic=self.clinic, title="Hours", source_type="url", locator=locator)
        )
        self.session.flush()

        invalid_models = {
            "singleton": Clinic(name="Another Clinic", currency="USD"),
            "service name": Service(clinic=self.clinic, name=" consultation ", duration_minutes=30),
            "duration": Service(clinic=self.clinic, name="Bad duration", duration_minutes=0),
            "staff email": User(
                clinic=self.clinic, display_name="Other", email=self.user.email, role="staff"
            ),
            "time range": Appointment(
                contact=self.contact, service=self.service, starts_at=start, ends_at=start
            ),
            "lead contact mismatch": Lead(
                contact=self.other_contact, conversation=self.conversation,
                source="web", summary="Wrong contact",
            ),
            "missing staff author": Message(
                conversation=self.conversation, author_kind="staff", content="Unattributed"
            ),
            "inbound delivery status": Message(
                conversation=self.conversation, author_kind="contact",
                content="Hi", delivery_status="sent",
            ),
            "missing inline text": KnowledgeSource(
                clinic=self.clinic, title="Empty", source_type="inline"
            ),
            "duplicate locator": KnowledgeSource(
                clinic=self.clinic, title="Duplicate", source_type="url", locator=locator
            ),
        }
        for rule, record in invalid_models.items():
            with self.subTest(rule=rule), self.assertRaises(IntegrityError):
                with self.session.begin_nested():
                    self.session.add(record)
                    self.session.flush()

        with self.assertRaises(IntegrityError):
            with self.session.begin_nested():
                self.session.delete(self.contact)
                self.session.flush()
