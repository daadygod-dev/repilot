"""Authentication, sessions, verification, recovery, suspension, CSRF."""
from __future__ import annotations

import unittest

from ptgen_service.auth import AuthService
from ptgen_service.errors import AuthorizationError, ConflictError, ValidationError
from tests.support import TEST_PASSWORD, ServiceTestCase


class TestRegistration(ServiceTestCase):
    def test_password_is_hashed(self):
        user = self.h.register(provision=False, verify=False)
        with self.h.services.db.read() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user.id,)).fetchone()
        self.assertTrue(row["password_hash"].startswith("scrypt$"))
        self.assertNotIn(TEST_PASSWORD, row["password_hash"])
        self.assertEqual(row["email"], "user@example.com")

    def test_email_normalized(self):
        user = self.h.register("User@Example.COM", provision=False, verify=False)
        self.assertEqual(user.email, "user@example.com")

    def test_duplicate_email(self):
        self.h.register(provision=False, verify=False)
        with self.assertRaises(ConflictError):
            self.h.register(provision=False, verify=False)

    def test_weak_password(self):
        with self.assertRaises(ValidationError):
            self.h.services.auth.register("weak@example.com", "short")

    def test_invalid_email(self):
        with self.assertRaises(ValidationError):
            self.h.services.auth.register("not-an-email", TEST_PASSWORD)

    def test_register_api(self):
        response = self.h.client.post("/auth/register", json={"email": "api@example.com", "password": TEST_PASSWORD})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["user"]["email"], "api@example.com")


class TestLoginAndSessions(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("login@example.com")

    def test_login_and_me(self):
        data = self.h.login(self.h.client, "login@example.com")
        self.assertIn("csrf_token", data)
        me = self.h.client.get("/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["email"], "login@example.com")

    def test_cookie_flags(self):
        response = self.h.client.post("/auth/login", json={"email": "login@example.com", "password": TEST_PASSWORD})
        cookie = response.headers["set-cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=lax", cookie)
        self.assertIn("Path=/", cookie)

    def test_wrong_password(self):
        response = self.h.client.post("/auth/login", json={"email": "login@example.com", "password": "wrong password value"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "INVALID_CREDENTIALS")

    def test_unknown_email_same_error(self):
        response = self.h.client.post("/auth/login", json={"email": "nobody@example.com", "password": TEST_PASSWORD})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "INVALID_CREDENTIALS")

    def test_logout(self):
        data = self.h.login(self.h.client, "login@example.com")
        response = self.h.client.post("/auth/logout", headers=self.h.csrf_headers(data))
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.h.client.get("/auth/me").status_code, 401)

    def test_session_expiry(self):
        self.h.login(self.h.client, "login@example.com")
        with self.h.services.db.transaction() as connection:
            connection.execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00Z'")
        response = self.h.client.get("/auth/me")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "SESSION_EXPIRED")

    def test_unauthenticated(self):
        self.assertEqual(self.h.client.get("/auth/me").status_code, 401)


class TestEmailAndRecovery(ServiceTestCase):
    def test_email_verification_single_use(self):
        user = self.h.register("verify@example.com", provision=False, verify=False)
        token = self.h.latest_email_token(user.email, "verify_email")
        first = self.h.client.post("/auth/verify-email", json={"token": token})
        self.assertEqual(first.status_code, 200, first.text)
        second = self.h.client.post("/auth/verify-email", json={"token": token})
        self.assertEqual(second.status_code, 422)
        self.h.login(self.h.client, user.email)
        self.assertTrue(self.h.client.get("/auth/me").json()["user"]["email_verified"])

    def test_password_reset(self):
        user = self.h.register("reset@example.com")
        self.h.login(self.h.client, user.email)
        request = self.h.client.post("/auth/password-reset/request", json={"email": user.email})
        self.assertEqual(request.status_code, 202)
        token = self.h.latest_email_token(user.email, "reset_password")
        new_password = "a completely new passphrase"
        confirm = self.h.client.post("/auth/password-reset/confirm", json={"token": token, "new_password": new_password})
        self.assertEqual(confirm.status_code, 200, confirm.text)
        self.assertEqual(self.h.client.get("/auth/me").status_code, 401)
        self.assertEqual(self.h.client.post("/auth/login", json={"email": user.email, "password": TEST_PASSWORD}).status_code, 401)
        self.assertEqual(self.h.client.post("/auth/login", json={"email": user.email, "password": new_password}).status_code, 200)

    def test_password_reset_unknown_email_does_not_enumerate(self):
        with self.h.services.db.read() as connection:
            before = connection.execute("SELECT COUNT(*) AS n FROM email_outbox").fetchone()["n"]
        response = self.h.client.post("/auth/password-reset/request", json={"email": "ghost@example.com"})
        self.assertEqual(response.status_code, 202)
        with self.h.services.db.read() as connection:
            after = connection.execute("SELECT COUNT(*) AS n FROM email_outbox").fetchone()["n"]
        self.assertEqual(before, after)

    def test_reset_token_single_use(self):
        user = self.h.register("reset2@example.com")
        self.h.client.post("/auth/password-reset/request", json={"email": user.email})
        token = self.h.latest_email_token(user.email, "reset_password")
        self.assertEqual(self.h.client.post("/auth/password-reset/confirm", json={"token": token, "new_password": "first new passphrase"}).status_code, 200)
        self.assertEqual(self.h.client.post("/auth/password-reset/confirm", json={"token": token, "new_password": "second new passphrase"}).status_code, 422)


class TestSuspensionAndCsrf(ServiceTestCase):
    def test_suspended_user_cannot_login(self):
        admin = self.h.register("admin@example.com", admin=True)
        user = self.h.register("victim@example.com")
        admin_client = self.h.new_client()
        admin_data = self.h.login(admin_client, admin.email)
        response = admin_client.post(f"/admin/users/{user.id}/suspend", headers=self.h.csrf_headers(admin_data))
        self.assertEqual(response.status_code, 200, response.text)
        denied = self.h.client.post("/auth/login", json={"email": user.email, "password": TEST_PASSWORD})
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["error"]["code"], "ACCOUNT_SUSPENDED")

    def test_suspension_revokes_sessions(self):
        admin = self.h.register("admin2@example.com", admin=True)
        user = self.h.register("victim2@example.com")
        user_client = self.h.new_client()
        self.h.login(user_client, user.email)
        admin_client = self.h.new_client()
        admin_data = self.h.login(admin_client, admin.email)
        admin_client.post(f"/admin/users/{user.id}/suspend", headers=self.h.csrf_headers(admin_data))
        self.assertEqual(user_client.get("/auth/me").status_code, 401)

    def test_csrf_required(self):
        user = self.h.register("csrf@example.com")
        self.h.login(self.h.client, user.email)
        missing = self.h.client.post("/projects", json={"name": "Lab"})
        self.assertEqual(missing.status_code, 403)
        self.assertEqual(missing.json()["error"]["code"], "CSRF_INVALID")

    def test_csrf_wrong_token(self):
        user = self.h.register("csrf2@example.com")
        self.h.login(self.h.client, user.email)
        wrong = self.h.client.post("/projects", json={"name": "Lab"}, headers={"X-CSRF-Token": "wrong"})
        self.assertEqual(wrong.status_code, 403)

    def test_csrf_valid(self):
        user = self.h.register("csrf3@example.com")
        data = self.h.login(self.h.client, user.email)
        good = self.h.client.post("/projects", json={"name": "Lab"}, headers=self.h.csrf_headers(data))
        self.assertEqual(good.status_code, 201, good.text)


if __name__ == "__main__":
    unittest.main()
