from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from fastapi.testclient import TestClient

from app.core.security import signing_key
from app.main import create_app
from phase4_test_support import Phase4DatabaseCase


class BookingTests(Phase4DatabaseCase):
    def test_timezone_booking_conflict_reschedule_cancel_and_expiry(self):
        def create_service(name):
            result = self.call("POST", "/services", {"name": name, "duration_minutes": 30})
            self.assertEqual(result.status_code, 201, result.text)
            return result.json()["id"]

        service_id = create_service("Consultation")
        other_service = create_service("Unassigned service")
        day = datetime.now(UTC).date() + timedelta(days=5)
        weekday = day.strftime("%A").lower()
        hours = {weekday: [{"opens_at": "09:00", "closes_at": "12:00"}]}
        clinic = self.call("PATCH", "/clinics/me", {"timezone": "Asia/Karachi"})
        self.assertEqual(clinic.status_code, 200, clinic.text)
        response = self.call("PUT", "/clinics/me/business-hours", hours)
        self.assertEqual(response.status_code, 200, response.text)
        response = self.call("POST", "/practitioners", {
            "name": "Demo practitioner", "working_hours": hours, "service_ids": [service_id],
            "time_off": [{"starts_at": f"{day}T09:00:00+05:00", "ends_at": f"{day}T09:30:00+05:00"}],
        })
        self.assertEqual(response.status_code, 201, response.text)
        policy = self.call("PUT", "/booking-rules", {"buffer_minutes": 15})
        self.assertEqual(policy.status_code, 200, policy.text)
        params = {"service_id": service_id, "day": day.isoformat()}
        self.assertEqual(self.call("GET", "/availability", params={**params, "service_id": other_service}).json(), [])
        response = self.call("GET", "/availability", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        slots = response.json()
        self.assertTrue(slots[0]["starts_at"].endswith("09:30:00+05:00"), slots)
        contacts = [self.contact(), self.contact()]
        claims = jwt.decode(slots[0]["token"], options={"verify_signature": False})
        claims["exp"] = datetime.now(UTC) - timedelta(minutes=1)
        expired = jwt.encode(claims, signing_key(self.settings), algorithm="HS256")
        stale = self.call("POST", "/appointments", {
            "contact_id": contacts[0], "request_id": str(uuid4()), "token": expired,
        })
        self.assertEqual(stale.status_code, 409, stale.text)
        self.assertEqual(stale.json()["detail"]["code"], "slot_expired")
        payloads = [{"contact_id": contact, "request_id": str(uuid4()), "token": slots[0]["token"]}
                    for contact in contacts]
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda payload: self.call("POST", "/appointments", payload), payloads))
        self.assertEqual(sorted(r.status_code for r in replies), [201, 409], [r.text for r in replies])
        first = 0 if replies[0].status_code == 201 else 1
        booking_id = replies[first].json()["id"]
        self.assertEqual(self.call("POST", "/appointments", payloads[first]).json()["id"], booking_id)
        self.assertEqual(self.call("POST", "/appointments", {
            "contact_id": contacts[1 - first], "request_id": str(uuid4()), "token": slots[1]["token"],
        }).status_code, 409)
        available = self.call("GET", "/availability", params=params).json()
        self.assertNotIn(slots[0]["starts_at"], [item["starts_at"] for item in available])
        moved = self.call("POST", f"/appointments/{booking_id}/reschedule", {
            "request_id": str(uuid4()), "token": slots[-1]["token"],
        })
        self.assertEqual(moved.status_code, 200, moved.text)
        cancelled = self.call("POST", f"/appointments/{booking_id}/cancel")
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(cancelled.json()["status"], "cancelled")

        prefix = "/api/v1/widget"
        headers = {"Origin": self.settings.auth_browser_origin, "X-Widget-Request": "1"}
        self.assertEqual(self.client.post(prefix + "/session", headers=headers).status_code, 200)
        chat = self.client.post(prefix + "/messages", headers=headers, json={
            "request_id": str(uuid4()), "message": f"I want to book Consultation on {day}",
        })
        self.assertEqual(chat.status_code, 200, chat.text)
        self.assertIn("Available on", chat.json()[-1]["content"])
        payload = {"request_id": str(uuid4()), "token": slots[0]["token"],
                   "display_name": "Synthetic Visitor", "email": "visitor@example.com"}
        visitor = self.client.post(prefix + "/booking/appointments", json=payload, headers=headers)
        self.assertEqual(visitor.status_code, 201, visitor.text)
        visitor_id = visitor.json()["id"]
        self.assertEqual(self.client.post(prefix + "/booking/appointments", json=payload,
                                          headers=headers).json()["id"], visitor_id)
        with TestClient(create_app(self.settings), base_url=self.settings.auth_browser_origin) as other:
            self.assertEqual(other.post(prefix + "/session", headers=headers).status_code, 200)
            self.assertEqual(other.get(prefix + "/booking/appointments/" + visitor_id).status_code, 404)
        self.assertEqual(self.client.get(prefix + "/booking/appointments").json()[0]["id"], visitor_id)
        self.assertEqual(self.call("PUT", "/booking-rules", {
            "deposit_required_service_ids": [service_id],
        }).status_code, 200)
        deposit = self.call("GET", "/availability", params=params)
        self.assertEqual(deposit.status_code, 409, deposit.text)
        self.assertEqual(deposit.json()["detail"]["code"], "deposit_required")
