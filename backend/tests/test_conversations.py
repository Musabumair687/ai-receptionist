from uuid import uuid4

from phase4_test_support import Phase4DatabaseCase


class ConversationTests(Phase4DatabaseCase):
    def test_close_reopen_and_archive(self):
        contact = self.contact()
        conversation = self.conversation(contact)
        path = f"/conversations/{conversation}"
        self.assertIsNotNone(self.call("PATCH", path, {"status": "closed"}).json()["closed_at"])
        listing = self.call("GET", "/conversations", params={"status": "closed"}).json()
        self.assertEqual(listing["items"][0]["id"], conversation)
        self.assertEqual(self.call("PATCH", path, {"status": "open"}).json()["status"], "open")
        unknown = {"contact_id": str(uuid4()), "channel": "web"}
        self.assertEqual(self.call("POST", "/conversations", unknown).status_code, 404)
        self.call("PATCH", path, {"status": "closed"})
        self.call("PATCH", f"/contacts/{contact}", {"active": False})
        self.assertEqual(self.call("PATCH", path, {"status": "open"}).status_code, 409)
