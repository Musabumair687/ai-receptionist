from unittest import TestCase

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.bootstrap_owner import provision_owner
from app.core.config import Settings
from app.main import create_app

from database_test_support import isolated_postgres, migration_config

ORIGIN = "https://clinic.example.com"
BROWSER_HEADERS = {"Origin": ORIGIN, "X-CSRF-Protection": "1"}
OWNER_EMAIL = "owner@example.com"
OWNER_PASSWORD = "demo owner password for tests"
STAFF_PASSWORD = "demo staff password for tests"
COOKIE = "receptionist_refresh"


class Phase3DatabaseCase(TestCase):
    def setUp(self):
        url = self.enterContext(isolated_postgres())
        self.engine = create_engine(url)
        self.addCleanup(self.engine.dispose)
        with self.engine.connect() as connection:
            command.upgrade(migration_config(connection), "head")
        with Session(self.engine) as db:
            provision_owner(
                db, email=OWNER_EMAIL, display_name="Clinic Owner", password=OWNER_PASSWORD,
                clinic_name="Example Clinic", timezone="UTC", currency="USD",
            )
        self.settings = Settings(
            _env_file=None, app_env="test", auth_browser_origin=ORIGIN,
            auth_signing_key="phase-three-test-key-testing-only-never-deploy",
            database_url=url.render_as_string(hide_password=False),
        )
        self.client = self.enterContext(TestClient(create_app(self.settings), base_url=ORIGIN))

    def login(self, email=OWNER_EMAIL, password=OWNER_PASSWORD):
        return self.client.post(
            "/api/v1/auth/login", json={"email": email, "password": password},
            headers=BROWSER_HEADERS,
        )

    def authorized(self, response=None):
        if response is None:
            response = self.login()
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def new_staff(self, owner_headers, *, email="staff@example.com"):
        response = self.client.post(
            "/api/v1/users", headers=owner_headers, json={"display_name": "Staff", "email": email}
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def activate_staff(self, invite, password=STAFF_PASSWORD):
        return self.client.post(
            "/api/v1/auth/activate", headers=BROWSER_HEADERS,
            json={"token": invite["activation_url"].split("#token=")[1], "password": password},
        )
