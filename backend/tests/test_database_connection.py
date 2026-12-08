from unittest import TestCase

from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.session import database_sessions, get_db
from app.main import create_app

from database_test_support import isolated_postgres


class DatabaseConnectionTests(TestCase):
    def test_request_session_disconnects_and_rolls_back_uncommitted_write(self):
        with isolated_postgres() as url:
            database_url = url.render_as_string(hide_password=False)
            with database_sessions(database_url) as factory:
                with factory.begin() as session:
                    self.assertEqual(session.scalar(text("SELECT 1")), 1)
                    session.execute(text("CREATE TABLE session_probe (id integer PRIMARY KEY)"))

            app = create_app(Settings(_env_file=None, database_url=database_url))
            sessions = []

            @app.post("/session-probe")
            def write(fail: bool, session: Session = Depends(get_db)):
                sessions.append(session)
                session.execute(text("INSERT INTO session_probe VALUES (1)"))
                if fail:
                    raise RuntimeError("intentional test failure")
                return {"ok": True}

            with TestClient(app, raise_server_exceptions=False) as client:
                self.assertEqual(client.post("/session-probe?fail=false").status_code, 200)
                self.assertEqual(client.post("/session-probe?fail=true").status_code, 500)

            self.assertEqual(len(sessions), 2)
            self.assertIsNot(sessions[0], sessions[1])
            self.assertTrue(all(not session.in_transaction() for session in sessions))
            with database_sessions(database_url) as factory:
                with factory() as session:
                    self.assertEqual(session.scalar(text("SELECT count(*) FROM session_probe")), 0)
