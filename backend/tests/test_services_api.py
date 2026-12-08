from phase3_test_support import Phase3DatabaseCase


class ServicesAPITests(Phase3DatabaseCase):
    def test_create_update_archive_restore_and_currency_conflict(self):
        owner = self.authorized()
        endpoint = "/api/v1/services"
        payload = {"name": "Consultation", "duration_minutes": 30, "price_minor_units": 15000}
        response = self.client.post(endpoint, headers=owner, json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        service_path = f"{endpoint}/{response.json()['id']}"
        duplicate = self.client.post(endpoint, headers=owner, json={**payload, "name": " consultation "})
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(
            self.client.patch(service_path, headers=owner, json={"duration_minutes": 0}).status_code, 422
        )
        result = self.client.patch(service_path, headers=owner, json={"duration_minutes": 45, "active": False})
        self.assertEqual(result.json()["duration_minutes"], 45)
        self.assertIsNotNone(result.json()["archived_at"])
        self.assertEqual(self.client.get(endpoint, headers=owner).json(), [])
        self.assertEqual(len(self.client.get(f"{endpoint}?include_inactive=true", headers=owner).json()), 1)
        self.assertEqual(
            self.client.patch("/api/v1/clinics/me", headers=owner, json={"currency": "GBP"}).status_code, 409
        )
        restored = self.client.patch(service_path, headers=owner, json={"active": True, "price_minor_units": None})
        self.assertEqual(restored.status_code, 200)
        self.assertIsNone(restored.json()["archived_at"])
