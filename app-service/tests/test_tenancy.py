"""Tenant isolation and deny-by-default authorization."""
from __future__ import annotations

import unittest

from ptgen_service.errors import AuthorizationError, NotFoundError
from tests.support import ServiceTestCase


class TestTenantIsolation(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user_a = self.h.register("a@example.com")
        self.user_b = self.h.register("b@example.com")

    def test_cross_user_project(self):
        project = self.h.services.projects.create(self.user_a.id, "A lab")
        with self.assertRaises(NotFoundError):
            self.h.services.projects.get(self.user_b.id, project.id)
        self.assertEqual(self.h.services.projects.list(self.user_b.id), [])
        with self.assertRaises(NotFoundError):
            self.h.services.projects.delete(self.user_b.id, project.id)
        self.assertEqual(self.h.services.projects.get(self.user_a.id, project.id).name, "A lab")

    def test_cross_user_job(self):
        job = self.h.services.jobs.create(self.user_a.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "idem-a")
        with self.assertRaises(NotFoundError):
            self.h.services.jobs.get(self.user_b.id, job.id)
        with self.assertRaises(NotFoundError):
            self.h.services.jobs.cancel(self.user_b.id, job.id)
        self.assertEqual(self.h.services.jobs.list(self.user_b.id), [])

    def test_cross_user_artifact(self):
        artifact = self.h.services.artifacts.store(self.user_a.id, "note.txt", b"hello")
        with self.assertRaises(NotFoundError):
            self.h.services.artifacts.get(self.user_b.id, artifact.id)
        with self.assertRaises(NotFoundError):
            self.h.services.artifacts.create_download_token(self.user_b.id, artifact.id)
        with self.assertRaises(NotFoundError):
            self.h.services.artifacts.read_for_download(
                self.user_b.id,
                artifact.id,
                self.h.services.artifacts.create_download_token(self.user_a.id, artifact.id).token,
            )

    def test_cross_user_usage(self):
        self.h.services.credits.reserve(self.user_a.id, 10, "spend-a", "hash-a")
        entry = self.h.services.credits.adjust(self.user_a.id, 5, "adj-a", "test")
        a_entries = self.h.services.credits.ledger(self.user_a.id)
        b_entries = self.h.services.credits.ledger(self.user_b.id)
        self.assertIn(entry.entry_id, {item.entry_id for item in a_entries})
        self.assertNotIn(entry.entry_id, {item.entry_id for item in b_entries})
        self.assertTrue(all(item.user_id == self.user_b.id for item in b_entries))
        self.assertEqual(self.h.services.credits.balance(self.user_b.id).balance, 100)

    def test_api_cross_user_project(self):
        client_a = self.h.new_client()
        client_b = self.h.new_client()
        data_a = self.h.login(client_a, self.user_a.email)
        self.h.login(client_b, self.user_b.email)
        created = client_a.post("/projects", json={"name": "A only"}, headers=self.h.csrf_headers(data_a))
        project_id = created.json()["project"]["id"]
        self.assertEqual(client_b.get(f"/projects/{project_id}").status_code, 404)
        self.assertEqual(client_b.delete(f"/projects/{project_id}").status_code, 403)  # no CSRF header
        self.assertEqual(client_b.get("/projects").json()["projects"], [])


class TestAdministrativeAuthorization(ServiceTestCase):
    def test_regular_user_cannot_suspend(self):
        regular = self.h.register("regular@example.com")
        victim = self.h.register("victim@example.com")
        with self.assertRaises(AuthorizationError) as caught:
            self.h.services.auth.suspend_user(regular, victim.id)
        self.assertEqual(caught.exception.code, "ADMIN_REQUIRED")

    def test_admin_can_suspend(self):
        admin = self.h.register("admin@example.com", admin=True)
        victim = self.h.register("victim@example.com")
        result = self.h.services.auth.suspend_user(admin, victim.id)
        self.assertEqual(result.status, "suspended")

    def test_api_regular_user_forbidden(self):
        regular = self.h.register("regular2@example.com")
        victim = self.h.register("victim2@example.com")
        data = self.h.login(self.h.client, regular.email)
        response = self.h.client.post(f"/admin/users/{victim.id}/suspend", headers=self.h.csrf_headers(data))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "ADMIN_REQUIRED")

    def test_admin_self_suspend_rejected(self):
        admin = self.h.register("admin2@example.com", admin=True)
        from ptgen_service.errors import ConflictError
        with self.assertRaises(ConflictError):
            self.h.services.auth.suspend_user(admin, admin.id)


if __name__ == "__main__":
    unittest.main()
