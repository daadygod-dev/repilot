"""HTTP API: auth flows, CSRF, tenancy, jobs, admin, abuse, headers."""
from __future__ import annotations

import unittest

from tests.support import TEST_PASSWORD, ServiceHarness, ServiceTestCase


class TestAuthApi(ServiceTestCase):
    def test_register_login_me_logout(self):
        registered = self.h.client.post("/auth/register", json={"email": "api@example.com", "password": TEST_PASSWORD})
        self.assertEqual(registered.status_code, 201, registered.text)
        data = self.h.login(self.h.client, "api@example.com")
        me = self.h.client.get("/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["email"], "api@example.com")
        logout = self.h.client.post("/auth/logout", headers=self.h.csrf_headers(data))
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(self.h.client.get("/auth/me").status_code, 401)

    def test_unauthenticated_project_access(self):
        self.assertEqual(self.h.client.get("/projects").status_code, 401)
        self.assertEqual(self.h.client.post("/projects", json={"name": "x"}).status_code, 401)

    def test_malformed_json(self):
        response = self.h.client.post("/projects", content="{not json", headers={"content-type": "application/json"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "REQUEST_INVALID")

    def test_oversized_body(self):
        harness = ServiceHarness(max_request_bytes=1024)
        try:
            response = harness.client.post("/auth/login", content="x" * 2000, headers={"content-type": "application/json"})
            self.assertEqual(response.status_code, 413)
            self.assertEqual(response.json()["error"]["code"], "REQUEST_TOO_LARGE")
        finally:
            harness.cleanup()

    def test_security_headers_and_request_id(self):
        response = self.h.client.get("/health/live", headers={"X-Request-ID": "test-corr-1"})
        self.assertEqual(response.headers["X-Request-ID"], "test-corr-1")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")

    def test_health(self):
        self.assertEqual(self.h.client.get("/health/live").status_code, 200)
        ready = self.h.client.get("/health/ready")
        self.assertEqual(ready.status_code, 200, ready.text)
        self.assertTrue(ready.json()["ready"])


class TestRateLimitApi(unittest.TestCase):
    def test_login_rate_limited(self):
        harness = ServiceHarness(login_rate_limit=2)
        try:
            harness.register("limited@example.com")
            first = harness.client.post("/auth/login", json={"email": "limited@example.com", "password": "wrong password value"})
            second = harness.client.post("/auth/login", json={"email": "limited@example.com", "password": "wrong password value"})
            third = harness.client.post("/auth/login", json={"email": "limited@example.com", "password": "wrong password value"})
            self.assertEqual(first.status_code, 401)
            self.assertEqual(second.status_code, 401)
            self.assertEqual(third.status_code, 429)
            self.assertEqual(third.json()["error"]["code"], "RATE_LIMITED")
        finally:
            harness.cleanup()


class TestJobsApi(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("jobsapi@example.com")
        self.session = self.h.login(self.h.client, self.user.email)

    def _headers(self, key: str = "api-idem-1") -> dict:
        return {**self.h.csrf_headers(self.session), "Idempotency-Key": key}

    def test_idempotency_key_required(self):
        response = self.h.client.post("/jobs", json={"request_text": "1 PC", "output_format": "pkt"}, headers=self.h.csrf_headers(self.session))
        self.assertEqual(response.status_code, 422)

    def test_create_and_cancel(self):
        created = self.h.client.post(
            "/jobs",
            json={"request_text": "1 PC, output pkt, Packet Tracer 9.0.1", "output_format": "pkt"},
            headers=self._headers(),
        )
        self.assertEqual(created.status_code, 201, created.text)
        job = created.json()["job"]
        self.assertEqual(job["status"], "queued")
        self.assertEqual(self.h.client.get("/usage/balance").json()["balance"], 90)
        cancelled = self.h.client.post(f"/jobs/{job['id']}/cancel", headers=self.h.csrf_headers(self.session))
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.json()["job"]["status"], "cancelled")
        self.assertEqual(self.h.client.get("/usage/balance").json()["balance"], 100)

    def test_pka_denied_on_free_plan(self):
        response = self.h.client.post(
            "/jobs",
            json={"request_text": "1 PC", "output_format": "pka"},
            headers=self._headers("api-idem-pka"),
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "PLAN_UPGRADE_REQUIRED")

    def test_cross_user_job(self):
        created = self.h.client.post(
            "/jobs",
            json={"request_text": "1 PC, output pkt, Packet Tracer 9.0.1", "output_format": "pkt"},
            headers=self._headers("api-idem-cross"),
        )
        job_id = created.json()["job"]["id"]
        other = self.h.register("otherjobs@example.com")
        other_client = self.h.new_client()
        other_session = self.h.login(other_client, other.email)
        self.assertEqual(other_client.get(f"/jobs/{job_id}").status_code, 404)
        self.assertEqual(other_client.post(f"/jobs/{job_id}/cancel", headers=self.h.csrf_headers(other_session)).status_code, 404)

    def test_list_jobs_owner_scoped(self):
        self.h.client.post(
            "/jobs",
            json={"request_text": "1 PC", "output_format": "pkt"},
            headers=self._headers("api-idem-list"),
        )
        other = self.h.register("listother@example.com")
        other_client = self.h.new_client()
        self.h.login(other_client, other.email)
        self.assertEqual(other_client.get("/jobs").json()["jobs"], [])


class TestInjectionApi(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("inject@example.com")
        self.session = self.h.login(self.h.client, self.user.email)

    def test_sql_injection_is_literal(self):
        payload = "'; DROP TABLE projects; --"
        created = self.h.client.post("/projects", json={"name": payload}, headers=self.h.csrf_headers(self.session))
        self.assertEqual(created.status_code, 201, created.text)
        listed = self.h.client.get("/projects").json()["projects"]
        self.assertEqual(listed[0]["name"], payload)
        with self.h.services.db.read() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"], 1)

    def test_html_payload_is_json(self):
        payload = "<script>alert(1)</script>"
        created = self.h.client.post("/projects", json={"name": payload}, headers=self.h.csrf_headers(self.session))
        self.assertEqual(created.status_code, 201)
        self.assertTrue(created.headers["content-type"].startswith("application/json"))
        self.assertEqual(created.json()["project"]["name"], payload)


if __name__ == "__main__":
    unittest.main()
