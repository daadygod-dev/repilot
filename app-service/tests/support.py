"""Shared service test harness."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from ptgen_service.api import create_app
from ptgen_service.config import Settings
from ptgen_service.entitlements import PlanDefinition
from ptgen_service.services import build_services

TEST_PASSWORD = "correct horse battery staple"
POSTGRES_URL = os.environ.get("PTGEN_TEST_DATABASE_URL")


def test_plans() -> list[PlanDefinition]:
    """SYNTHETIC plan values for tests only. They are not product policy."""
    return [
        PlanDefinition("free_test", "Free test", ("pkt_generation",), 100, 10, 0, "calendar_month", False, "block", True),
        PlanDefinition("pro_test", "Pro test", ("pkt_generation", "pka_generation"), 1000, 5, 20, "calendar_month", False, "block", False),
    ]


def _truncate_all(database) -> None:
    with database.transaction() as connection:
        rows = connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
        ).fetchall()
        names = [row["table_name"] for row in rows if row["table_name"] != "schema_migrations"]
        if names:
            connection.execute("TRUNCATE TABLE " + ", ".join(names) + " RESTART IDENTITY CASCADE")


class ServiceHarness:
    def __init__(self, **settings_overrides) -> None:
        self._temp = tempfile.TemporaryDirectory()
        root = Path(self._temp.name)
        defaults = dict(
            database_path=root / "service.db",
            artifact_root=root / "artifacts",
            secret_key="test-secret-key-" + "x" * 48,
            cookie_secure=False,
            environment="test",
            login_rate_limit=1000,
            api_rate_limit=10000,
        )
        if POSTGRES_URL:
            defaults["database_url"] = POSTGRES_URL
        defaults.update(settings_overrides)
        self.settings = Settings(**defaults)
        self.services = build_services(self.settings, plans=None)
        if POSTGRES_URL:
            _truncate_all(self.services.db)
        self.services.entitlements.install_plans(test_plans())
        self.app = create_app(self.services)
        self.client = TestClient(self.app)

    def cleanup(self) -> None:
        self.services.db.close()
        self._temp.cleanup()

    def new_client(self) -> TestClient:
        return TestClient(self.app)

    def register(self, email: str = "user@example.com", password: str = TEST_PASSWORD, provision: bool = True, verify: bool = True, admin: bool = False):
        user = self.services.auth.register(email, password)
        if provision:
            self.services.provision_user(user.id)
        if admin:
            with self.services.db.transaction() as connection:
                connection.execute("UPDATE users SET role = 'admin' WHERE id = ?", (user.id,))
            user = self.services.auth.get_user(user.id)
        if verify:
            with self.services.db.transaction() as connection:
                connection.execute("UPDATE users SET email_verified = 1 WHERE id = ?", (user.id,))
            user = self.services.auth.get_user(user.id)
        return user

    def login(self, client: TestClient, email: str, password: str = TEST_PASSWORD) -> dict:
        response = client.post("/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        return response.json()

    def latest_email_token(self, email: str, purpose: str) -> str:
        with self.services.db.read() as connection:
            row = connection.execute(
                "SELECT body FROM email_outbox WHERE to_email = ? AND purpose = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                (email.lower(), purpose),
            ).fetchone()
        assert row is not None, f"no {purpose} email for {email}"
        return row["body"].split("Use this token: ", 1)[1].strip()

    def csrf_headers(self, login_data: dict) -> dict:
        return {"X-CSRF-Token": login_data["csrf_token"]}


class ServiceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.h = ServiceHarness()

    def tearDown(self) -> None:
        self.h.cleanup()
