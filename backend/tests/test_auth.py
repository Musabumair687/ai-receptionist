from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import security
from app.models import AuthRefreshToken, AuthSession, User
from app.services.auth_service import rotate

from phase3_test_support import BROWSER_HEADERS, COOKIE, OWNER_EMAIL, ORIGIN, Phase3DatabaseCase


class AuthTests(Phase3DatabaseCase):
    def test_login_csrf_and_password_storage(self):
        denied = self.client.post(
            "/api/v1/auth/login",
            headers={**BROWSER_HEADERS, "Origin": "https://outside.example.com"},
            json={"email": OWNER_EMAIL, "password": "guess"},
        )
        self.assertEqual(denied.status_code, 403)
        redacted = self.login(password="sensitive-" * 20)
        self.assertEqual(redacted.status_code, 422)
        self.assertNotIn("sensitive", redacted.text)
        invalid = self.login(password="incorrect")
        unknown = self.login(email="unknown@example.com")
        self.assertEqual((invalid.status_code, invalid.json()), (unknown.status_code, unknown.json()))

        signed_in = self.login()
        headers = self.authorized(signed_in)
        cookie = signed_in.headers["set-cookie"]
        for expected in ("HttpOnly", "Secure", "SameSite=lax", "Path=/api/v1/auth"):
            self.assertIn(expected, cookie)
        self.assertNotIn("refresh", signed_in.json())
        self.assertEqual(signed_in.headers["cache-control"], "no-store")
        self.assertEqual(self.client.get("/api/v1/auth/me", headers=headers).status_code, 200)
        with Session(self.engine) as db:
            owner = db.scalar(select(User).where(User.email == OWNER_EMAIL))
            self.assertTrue(owner.password_hash.startswith("$argon2id$"))
            refresh = db.scalar(select(AuthRefreshToken))
            self.assertEqual(refresh.digest, security.token_digest(signed_in.cookies[COOKIE]))

    def test_expired_or_wrongly_signed_access_tokens_are_rejected(self):
        signed_in = self.login()
        token = signed_in.json()["access_token"]
        key = self.settings.auth_signing_key.get_secret_value()
        claims = jwt.decode(token, key, algorithms=["HS256"], options={"verify_aud": False})
        for changes, signing_key in (
            ({"exp": datetime.now(UTC) - timedelta(seconds=1)}, key),
            ({"iss": "https://outside.example.com"}, key),
            ({}, "some-other-installation-key-not-equal-to-the-real-key"),
        ):
            with self.subTest(changes=changes):
                altered = jwt.encode({**claims, **changes}, signing_key, algorithm="HS256")
                response = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {altered}"})
                self.assertEqual(response.status_code, 401)

    def test_refresh_and_logout_revoke_access(self):
        initial = self.login()
        headers = self.authorized(initial)
        denied = self.client.post("/api/v1/auth/refresh", headers={"Origin": ORIGIN})
        self.assertEqual(denied.status_code, 403)

        refreshed = self.client.post("/api/v1/auth/refresh", headers=BROWSER_HEADERS)
        refreshed_headers = self.authorized(refreshed)
        self.assertNotEqual(initial.cookies[COOKIE], refreshed.cookies[COOKIE])
        logout = self.client.post("/api/v1/auth/logout", headers=BROWSER_HEADERS)
        self.assertEqual(logout.status_code, 204)
        self.assertIn("Max-Age=0", logout.headers["set-cookie"])
        for token_headers in (headers, refreshed_headers):
            self.assertEqual(self.client.get("/api/v1/auth/me", headers=token_headers).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/refresh", headers=BROWSER_HEADERS).status_code, 401)

    def test_concurrent_reuse_revokes_the_session(self):
        signed_in = self.login()
        initial_token = signed_in.cookies[COOKIE]

        def try_rotate():
            with Session(self.engine) as db:
                try:
                    return rotate(db, self.settings, initial_token)
                except HTTPException as exc:
                    self.assertEqual(exc.status_code, 401)
                    return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            winners = [item for item in pool.map(lambda _: try_rotate(), range(2)) if item is not None]
        self.assertEqual(len(winners), 1)
        header = {"Authorization": f"Bearer {winners[0].access_token}"}
        self.assertEqual(self.client.get("/api/v1/auth/me", headers=header).status_code, 401)
        with Session(self.engine) as db:
            self.assertIsNotNone(db.scalar(select(AuthSession)).revoked_at)

    def test_idle_session_expiry_and_login_throttle(self):
        signed_in = self.login()
        auth = self.authorized(signed_in)
        with Session(self.engine) as db:
            session = db.scalar(select(AuthSession))
            session.created_at = datetime.now(UTC) - timedelta(days=8)
            session.last_refreshed_at = session.created_at
            db.commit()
        self.assertEqual(self.client.get("/api/v1/auth/me", headers=auth).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/refresh", headers=BROWSER_HEADERS).status_code, 401)
        for _ in range(8):
            self.assertEqual(self.login(email="blocked@example.com", password="guess").status_code, 401)
        self.assertEqual(self.login(email="blocked@example.com", password="guess").status_code, 429)
