from phase4_test_support import Phase4DatabaseCase


class MessageTests(Phase4DatabaseCase):
    def test_attribution_chronological_history_and_close(self):
        conversation = self.conversation(self.contact())
        path = f"/conversations/{conversation}/messages"
        first = self.call("POST", path, {"direction": "inbound", "content": "First"})
        self.assertEqual(first.status_code, 201, first.text)
        self.assertIsNone(first.json()["author_user_id"])
        outbound = self.call("POST", path, {"direction": "outbound", "content": "Reply"})
        self.assertEqual(outbound.status_code, 201, outbound.text)
        self.assertEqual(outbound.json()["author_kind"], "staff")
        self.assertIsNotNone(outbound.json()["author_user_id"])
        malformed = {"direction": "inbound", "content": "invalid\x00text"}
        self.assertEqual(self.call("POST", path, malformed).status_code, 422)

        page = self.call("GET", path, params={"limit": 1}).json()
        self.assertEqual(page["items"][0]["id"], first.json()["id"])
        following = self.call("GET", path, params={"cursor": page["next_cursor"]}).json()
        self.assertEqual(following["items"][0]["id"], outbound.json()["id"])

        self.call("PATCH", f"/conversations/{conversation}", {"status": "closed"})
        self.assertEqual(self.call("POST", path, {"direction": "inbound", "content": "Late"}).status_code, 409)
        self.assertEqual(len(self.call("GET", path).json()["items"]), 2)
