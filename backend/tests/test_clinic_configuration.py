from phase3_test_support import Phase3DatabaseCase


class ClinicConfigurationTests(Phase3DatabaseCase):
    def test_profile_and_configuration_persist(self):
        owner = self.authorized()
        profile = "/api/v1/clinics/me"
        updated = self.client.patch(
            profile, headers=owner, json={"name": "Updated Clinic", "timezone": "Europe/London", "currency": "GBP"}
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(self.client.get(profile, headers=owner).json()["currency"], "GBP")
        for invalid in ({"timezone": "invalid"}, {"currency": "ZZZ"}, {"name": None}):
            self.assertEqual(self.client.patch(profile, headers=owner, json=invalid).status_code, 422)

        hours = {"monday": [
            {"opens_at": "09:00", "closes_at": "12:00"},
            {"opens_at": "13:00", "closes_at": "24:00"},
        ]}
        saved = self.client.put(f"{profile}/business-hours", headers=owner, json=hours)
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(self.client.get(f"{profile}/business-hours", headers=owner).json()["tuesday"], [])
        hours["monday"][1]["opens_at"] = "11:00"
        self.assertEqual(self.client.put(f"{profile}/business-hours", headers=owner, json=hours).status_code, 422)

        settings = {
            "enabled": True, "welcome_message": "Welcome to the clinic",
            "response_language": "en-GB", "handoff_preference": "when_needed",
        }
        self.assertEqual(self.client.put(f"{profile}/ai-settings", headers=owner, json=settings).status_code, 200)
        self.assertEqual(self.client.get(f"{profile}/ai-settings", headers=owner).json(), settings)
