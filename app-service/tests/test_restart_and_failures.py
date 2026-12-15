"""Restart persistence and database transaction rollback."""
from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from ptgen_service.api import create_app
from ptgen_service.services import build_services
from tests.support import ServiceTestCase


class TestRestart(ServiceTestCase):
    def test_session_and_project_survive_restart(self):
        user = self.h.register("restart@example.com")
        session = self.h.login(self.h.client, user.email)
        created = self.h.client.post("/projects", json={"name": "Persisted"}, headers=self.h.csrf_headers(session))
        project_id = created.json()["project"]["id"]
        cookie = self.h.client.cookies.get(self.h.settings.cookie_name)
        self.assertTrue(cookie)

        restarted_services = build_services(self.h.settings)
        self.addCleanup(restarted_services.db.close)
        restarted_client = TestClient(create_app(restarted_services))
        restarted_client.cookies.set(self.h.settings.cookie_name, cookie)

        self.assertEqual(restarted_client.get("/auth/me").status_code, 200)
        projects = restarted_client.get("/projects").json()["projects"]
        self.assertIn(project_id, {project["id"] for project in projects})

    def test_reservation_survives_restart(self):
        user = self.h.register("restart-credit@example.com")
        reservation = self.h.services.credits.reserve(user.id, 30, "restart-hold", "hash")
        restarted = build_services(self.h.settings)
        self.addCleanup(restarted.db.close)
        self.assertEqual(restarted.credits.balance(user.id).balance, 70)
        self.assertEqual(restarted.credits.reservation(reservation.id).status, "reserved")


class TestTransactionFailure(ServiceTestCase):
    def _install_failing_trigger(self, table: str, entry_type: str) -> None:
        database = self.h.services.db
        if database.dialect == "sqlite":
            with database.transaction() as connection:
                connection.execute(
                    f"CREATE TRIGGER fail_{table} BEFORE INSERT ON {table} "
                    f"WHEN NEW.type = '{entry_type}' BEGIN SELECT RAISE(ABORT, 'forced failure'); END"
                )
        else:
            with database.transaction() as connection:
                connection.execute(
                    f"CREATE OR REPLACE FUNCTION fail_{table}() RETURNS trigger AS $$ "
                    f"BEGIN RAISE EXCEPTION 'forced failure'; END; $$ LANGUAGE plpgsql"
                )
                connection.execute(
                    f"CREATE TRIGGER fail_{table} BEFORE INSERT ON {table} FOR EACH ROW "
                    f"WHEN (NEW.type = '{entry_type}') EXECUTE FUNCTION fail_{table}()"
                )

    def test_forced_ledger_failure_rolls_back(self):
        user = self.h.register("rollback@example.com")
        self._install_failing_trigger("credit_ledger", "reserve")
        with self.assertRaises(Exception):
            self.h.services.credits.reserve(user.id, 40, "will-fail", "hash")
        self.assertEqual(self.h.services.credits.balance(user.id).balance, 100)
        with self.h.services.db.read() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) AS n FROM credit_reservations").fetchone()["n"], 0)
            self.assertEqual(connection.execute("SELECT COUNT(*) AS n FROM credit_ledger WHERE type = 'reserve'").fetchone()["n"], 0)

    def test_forced_adjustment_failure_rolls_back(self):
        user = self.h.register("rollback2@example.com")
        self._install_failing_trigger("credit_ledger", "adjustment")
        with self.assertRaises(Exception):
            self.h.services.credits.adjust(user.id, 50, "will-fail", "test")
        self.assertEqual(self.h.services.credits.balance(user.id).balance, 100)


if __name__ == "__main__":
    unittest.main()
