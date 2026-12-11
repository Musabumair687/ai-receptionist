from phase4_test_support import Phase4DatabaseCase


class LeadTests(Phase4DatabaseCase):
    def test_association_and_transitions(self):
        contact = self.contact()
        other_contact = self.contact()
        conversation = self.conversation(contact)
        payload = {
            "contact_id": contact, "conversation_id": conversation,
            "source": "web", "summary": "Requested a consultation",
        }
        self.assertEqual(self.call("POST", "/leads", {**payload, "contact_id": other_contact}).status_code, 409)
        response = self.call("POST", "/leads", payload)
        self.assertEqual(response.status_code, 201, response.text)
        lead = response.json()
        path = f"/leads/{lead['id']}"
        self.assertEqual(self.call("PATCH", path, {"status": "converted"}).status_code, 409)
        for status in ("contacted", "qualified", "lost"):
            self.assertEqual(self.call("PATCH", path, {"status": status}).json()["status"], status)
        self.assertEqual(self.call("PATCH", path, {"status": "new"}).status_code, 409)
        listing = self.call("GET", "/leads", params={"status": "lost"}).json()
        self.assertEqual(listing["items"][0]["id"], lead["id"])
