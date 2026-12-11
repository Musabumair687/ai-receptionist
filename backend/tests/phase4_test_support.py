from phase3_test_support import Phase3DatabaseCase


class Phase4DatabaseCase(Phase3DatabaseCase):
    def setUp(self):
        super().setUp()
        self.owner = self.authorized()

    def call(self, method, path, payload=None, *, headers=None, params=None):
        return self.client.request(
            method, f"/api/v1{path}", json=payload, params=params,
            headers=self.owner if headers is None else headers,
        )

    def contact(self, **payload):
        response = self.call("POST", "/contacts", payload)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def conversation(self, contact_id):
        response = self.call("POST", "/conversations", {"contact_id": contact_id, "channel": "web"})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]
