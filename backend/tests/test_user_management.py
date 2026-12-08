from sqlalchemy.orm import Session

from app.bootstrap_owner import provision_owner

from phase3_test_support import OWNER_EMAIL, OWNER_PASSWORD, Phase3DatabaseCase, STAFF_PASSWORD


class UserManagementTests(Phase3DatabaseCase):
    def test_provisioning_and_archival_revoke_access(self):
        owner = self.authorized()
        invite = self.new_staff(owner)
        self.assertEqual(self.activate_staff(invite).status_code, 204)
        self.assertEqual(self.activate_staff(invite).status_code, 401)
        staff = self.authorized(self.login(email=invite["user"]["email"], password=STAFF_PASSWORD))
        staff_path = f"/api/v1/users/{invite['user']['id']}"
        archived = self.client.patch(staff_path, headers=owner, json={"active": False})
        self.assertEqual(archived.status_code, 200, archived.text)
        self.assertEqual(self.client.get("/api/v1/auth/me", headers=staff).status_code, 401)
        self.assertEqual(self.login(email=invite["user"]["email"], password=STAFF_PASSWORD).status_code, 401)
        self.assertEqual(self.client.post(f"{staff_path}/activation", headers=owner).status_code, 409)

    def test_owner_cannot_be_changed_through_staff_api_or_rebootstrapped(self):
        owner = self.authorized()
        user_id = self.client.get("/api/v1/auth/me", headers=owner).json()["id"]
        self.assertEqual(
            self.client.patch(f"/api/v1/users/{user_id}", headers=owner, json={"active": False}).status_code, 404
        )
        with Session(self.engine) as db:
            with self.assertRaisesRegex(ValueError, "already been provisioned"):
                provision_owner(
                    db, email=OWNER_EMAIL, display_name="Second", password=OWNER_PASSWORD,
                    clinic_name=None, timezone="UTC", currency=None,
                )
