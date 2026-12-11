from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Contact, Conversation, Lead, Message, User
from app.schemas.contact import ContactCreate
from app.services.intake_service import record_intake

from phase4_test_support import Phase4DatabaseCase


class BusinessWorkflowTests(Phase4DatabaseCase):
    def test_intake_commits_related_records_and_rolls_back_on_error(self):
        with Session(self.engine) as db, db.begin():
            owner = db.scalar(select(User).where(User.role == "owner"))
            contact, conversation, message, lead = record_intake(
                db, owner, channel="web", content="Interested in a consultation",
                new_contact=ContactCreate(display_name="Customer"),
                new_lead={"source": "web", "summary": "Consultation enquiry"},
            )
            self.assertEqual(conversation.contact_id, contact.id)
            self.assertEqual(message.conversation_id, conversation.id)
            self.assertEqual((lead.contact_id, lead.conversation_id), (contact.id, conversation.id))
            with self.assertRaises(HTTPException) as exception:
                record_intake(
                    db, owner, channel="web", content="This should roll back",
                    new_contact=ContactCreate(display_name="Incomplete"),
                    new_lead={"source": "web", "summary": "Missing service", "service_id": uuid4()},
                )
            self.assertEqual(exception.exception.status_code, 404)

        with Session(self.engine) as db:
            for model in (Contact, Conversation, Message, Lead):
                self.assertEqual(db.scalar(select(func.count()).select_from(model)), 1)
