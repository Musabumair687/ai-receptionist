from phase3_test_support import Phase3DatabaseCase, STAFF_PASSWORD


class PermissionTests(Phase3DatabaseCase):
    def test_staff_can_read_but_owner_operations_are_forbidden(self):
        owner = self.authorized()
        invite = self.new_staff(owner)
        self.assertEqual(self.activate_staff(invite).status_code, 204)
        staff = self.authorized(self.login(email=invite["user"]["email"], password=STAFF_PASSWORD))
        self.assertEqual(self.client.get("/api/v1/clinics/me").status_code, 401)
        for path in ("/clinics/me", "/clinics/me/business-hours", "/services"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(f"/api/v1{path}", headers=staff).status_code, 200)
        for method, path, payload in (
            ("PATCH", "/clinics/me", {"name": "Changed"}),
            ("PUT", "/clinics/me/business-hours", {}),
            ("GET", "/clinics/me/ai-settings", None),
            ("GET", "/services?include_inactive=true", None),
            ("POST", "/services", {"name": "Test", "duration_minutes": 10}),
            ("GET", "/users", None),
            ("POST", "/users", {"display_name": "Other", "email": "other@example.com"}),
        ):
            with self.subTest(path=path, method=method):
                response = self.client.request(method, f"/api/v1{path}", headers=staff, json=payload)
                self.assertEqual(response.status_code, 403, response.text)
