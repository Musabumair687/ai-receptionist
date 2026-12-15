from datetime import UTC, datetime, timedelta
from unittest import TestCase
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import WidgetSession
from app.schemas.widget import WidgetMessageCreate
from app.services.channel_messages import normalize_message
from app.services.widget_service import find_session
from phase4_test_support import Phase4DatabaseCase

HEADERS = {"Origin": "https://clinic.example.com", "X-Widget-Request": "1"}
PREFIX = "/api/v1/widget"


class ChannelTests(TestCase):
    def test_simulated_social_channels_share_the_receptionist_contract(self):
        conversation_id = uuid4()
        payload = WidgetMessageCreate(request_id=uuid4(), message="  Hello  ")
        expected = normalize_message("website", conversation_id, payload).turn
        for channel in ("whatsapp", "instagram"):
            result = normalize_message(channel, conversation_id, payload)
            self.assertEqual(result.channel, channel)
            self.assertEqual(result.turn, expected)


class WidgetTests(Phase4DatabaseCase):
    def post(self, path, body=None, headers=HEADERS):
        return self.client.post(PREFIX + path, json=body, headers=headers)

    def test_session_isolation_idempotency_memory_and_end(self):
        service = self.call("POST", "/services", {
            "name": "Lip Filler", "duration_minutes": 30, "price_minor_units": 17500,
        })
        self.assertEqual(service.status_code, 201, service.text)
        self.assertEqual(self.client.get(PREFIX + "/messages").status_code, 401)
        attacker = "A" * 43
        self.client.cookies.set("clinic_widget", attacker, domain="clinic.example.com", path=PREFIX)
        start = self.post("/session")
        self.assertEqual(start.status_code, 200, start.text)
        self.assertIn("HttpOnly", start.headers["set-cookie"])
        self.assertIn("Secure", start.headers["set-cookie"])
        self.assertIn("SameSite=strict", start.headers["set-cookie"])
        token = self.client.cookies.get("clinic_widget", path=PREFIX)
        self.assertNotEqual(token, attacker)
        with Session(self.engine) as db:
            self.assertIsNone(find_session(db, token, uuid4()))
        payload = {"request_id": str(uuid4()), "message": "I'm interested in Lip Filler"}
        self.assertEqual(len(self.post("/messages", payload).json()), 2)
        followup = {"request_id": str(uuid4()), "message": "Pricing"}
        reply = self.post("/messages", followup)
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertIn("175.00", reply.json()[-1]["content"])
        self.assertEqual(len(reply.json()), 4)
        self.assertEqual(self.post("/messages", followup).json(), reply.json())
        self.assertEqual(self.post("/session").json(), reply.json())

        with TestClient(create_app(self.settings), base_url="https://clinic.example.com") as other:
            self.assertEqual(other.get(PREFIX + "/messages").status_code, 401)
            self.assertEqual(other.post(PREFIX + "/session", headers=HEADERS).json(), [])
            self.assertEqual(other.get(PREFIX + "/messages").json(), [])

        self.assertEqual(self.post("/session/end").status_code, 204)
        self.client.cookies.set("clinic_widget", token, domain="clinic.example.com", path=PREFIX)
        self.assertEqual(self.client.get(PREFIX + "/messages").status_code, 401)

    def test_origin_validation_expiry_and_limits(self):
        self.assertEqual(self.post("/session", headers={"Origin": "https://evil.example"}).status_code, 403)
        self.assertEqual(self.post("/session").status_code, 200)
        for message in ("  ", "x" * 4001, "bad\x00text"):
            response = self.post("/messages", {"request_id": str(uuid4()), "message": message})
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.post("/messages", {
            "request_id": str(uuid4()), "message": "Hi", "clinic_id": str(uuid4()),
        }).status_code, 422)
        payload = {"request_id": str(uuid4()), "message": "Hi"}
        for _ in range(15):
            self.assertEqual(self.post("/messages", payload).status_code, 200)
        self.assertEqual(self.post("/messages", payload).status_code, 429)
        with self.engine.begin() as connection:
            connection.execute(update(WidgetSession).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
        self.assertEqual(self.client.get(PREFIX + "/messages").status_code, 401)
        for _ in range(11):
            self.assertEqual(self.post("/session").status_code, 200)
            self.client.cookies.clear()
        self.assertEqual(self.post("/session").status_code, 429)
