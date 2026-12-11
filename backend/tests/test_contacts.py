from concurrent.futures import ThreadPoolExecutor

from phase3_test_support import STAFF_PASSWORD
from phase4_test_support import Phase4DatabaseCase


class ContactTests(Phase4DatabaseCase):
    def test_matching_confirmation_and_filtered_pagination(self):
        contact = self.contact(email="Family@EXAMPLE.COM", display_name="First")
        payload = {"email": "family@example.com"}
        duplicate = self.call("POST", "/contacts", payload)
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.json()["detail"]["candidate_ids"], [contact])
        self.assertNotEqual(self.contact(**payload, allow_shared_identity=True), contact)

        params = {"limit": 1, **payload}
        first = self.call("GET", "/contacts", params=params).json()
        params["cursor"] = first["next_cursor"]
        second = self.call("GET", "/contacts", params=params).json()
        self.assertNotEqual(first["items"][0]["id"], second["items"][0]["id"])
        self.assertIsNone(second["next_cursor"])
        params["email"] = "another@example.com"
        self.assertEqual(self.call("GET", "/contacts", params=params).status_code, 422)

    def test_concurrent_duplicate_is_rejected(self):
        def submit(_):
            return self.call("POST", "/contacts", {"phone_e164": "+441234567890"}).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(submit, range(2))), [201, 409])

    def test_owner_only_archival(self):
        path = f"/contacts/{self.contact()}"
        invite = self.new_staff(self.owner)
        self.assertEqual(self.activate_staff(invite).status_code, 204)
        staff = self.authorized(self.login(email=invite["user"]["email"], password=STAFF_PASSWORD))
        self.assertEqual(self.call("GET", path, headers={}).status_code, 401)
        self.assertEqual(self.call("PATCH", path, {"display_name": "New"}, headers=staff).status_code, 200)
        self.assertEqual(self.call("PATCH", path, {"active": False}, headers=staff).status_code, 403)
        self.assertEqual(self.call("PATCH", path, {"active": False}).status_code, 200)
        self.assertEqual(self.call("GET", "/contacts").json()["items"], [])
