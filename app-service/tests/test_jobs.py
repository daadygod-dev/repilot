"""Jobs: creation, state machine, worker, recovery, reconciliation."""
from __future__ import annotations

import unittest

from ptgen_service.errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from ptgen_service.jobs import ArtifactInput, ProcessorOutcome
from tests.support import ServiceTestCase


class TestJobCreation(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("jobs@example.com")
        self.jobs = self.h.services.jobs
        self.credits = self.h.services.credits

    def test_create_queued_with_reservation(self):
        job = self.jobs.create(self.user.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "idem-1")
        self.assertEqual(job.status, "queued")
        self.assertIsNotNone(job.reservation_id)
        self.assertEqual(self.credits.reservation(job.reservation_id).status, "reserved")
        self.assertEqual(self.credits.balance(self.user.id).balance, 90)
        self.assertNotEqual(job.kb_version, "unknown")
        self.assertNotEqual(job.core_version, "unknown")

    def test_idempotent_create(self):
        first = self.jobs.create(self.user.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "idem-2")
        second = self.jobs.create(self.user.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "idem-2")
        self.assertEqual(first.id, second.id)
        self.assertEqual(self.credits.balance(self.user.id).balance, 90)
        with self.h.services.db.read() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) AS n FROM credit_reservations").fetchone()["n"], 1)

    def test_same_key_different_payload(self):
        self.jobs.create(self.user.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "idem-3")
        with self.assertRaises(ConflictError):
            self.jobs.create(self.user.id, "2 PCs, output pkt, Packet Tracer 9.0.1", "pkt", "idem-3")

    def test_pka_requires_entitlement(self):
        with self.assertRaises(AuthorizationError):
            self.jobs.create(self.user.id, "1 PC, output pka, Packet Tracer 9.0.1", "pka", "idem-4")

    def test_project_ownership(self):
        other = self.h.register("other@example.com")
        project = self.h.services.projects.create(other.id, "Other")
        with self.assertRaises(NotFoundError):
            self.jobs.create(self.user.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "idem-5", project.id)

    def test_invalid_input(self):
        for text, fmt, key in (("", "pkt", "k"), ("1 PC", "zip", "k"), ("1 PC", "pkt", "")):
            with self.assertRaises(ValidationError):
                self.jobs.create(self.user.id, text, fmt, key)


class TestJobStateMachine(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("states@example.com")
        self.jobs = self.h.services.jobs
        self.credits = self.h.services.credits
        self.job = self.jobs.create(self.user.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "state-1")

    def test_claim(self):
        claimed = self.jobs.claim_next()
        self.assertIsNotNone(claimed)
        self.assertEqual(claimed.status, "processing")
        self.assertEqual(claimed.attempts, 1)
        self.assertIsNotNone(claimed.lease_expires_at)
        self.assertIsNone(self.jobs.claim_next())

    def test_complete_requires_claim(self):
        with self.assertRaises(ConflictError):
            self.jobs.complete(self.job.id)

    def test_complete_flow(self):
        self.jobs.claim_next()
        validating = self.jobs.mark_validating(self.job.id)
        self.assertEqual(validating.status, "validating")
        done = self.jobs.complete(self.job.id, {"overall_status": "pass"})
        self.assertEqual(done.status, "completed")
        self.assertEqual(self.credits.reservation(done.reservation_id).status, "consumed")

    def test_fail_refunds(self):
        self.jobs.claim_next()
        failed = self.jobs.fail(self.job.id, "TEST_FAILURE", "boom")
        self.assertEqual(failed.status, "failed")
        self.assertEqual(self.credits.reservation(failed.reservation_id).status, "released")
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_cancel_queued_refunds(self):
        cancelled = self.jobs.cancel(self.user.id, self.job.id)
        self.assertEqual(cancelled.status, "cancelled")
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_cancel_completed_rejected(self):
        self.jobs.claim_next()
        self.jobs.mark_validating(self.job.id)
        self.jobs.complete(self.job.id)
        with self.assertRaises(ConflictError):
            self.jobs.cancel(self.user.id, self.job.id)


class TestWorker(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("worker@example.com")
        self.jobs = self.h.services.jobs
        self.credits = self.h.services.credits
        self.job = self.jobs.create(self.user.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "worker-1")

    def test_success_with_artifact(self):
        def processor(job):
            return ProcessorOutcome(
                True,
                {"overall_status": "pass"},
                artifact=ArtifactInput("report.txt", b"offline report", "text/plain"),
            )

        result = self.jobs.process_once(processor)
        self.assertEqual(result.status, "completed")
        self.assertEqual(self.credits.reservation(result.reservation_id).status, "consumed")
        artifacts = self.h.services.artifacts.list(self.user.id)
        self.assertEqual(len(artifacts), 1)
        self.assertEqual(artifacts[0].filename, "report.txt")

    def test_failure_refunds(self):
        def processor(job):
            return ProcessorOutcome(False, failure_code="OFFLINE_ONLY", failure_message="export unavailable")

        result = self.jobs.process_once(processor)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.failure_code, "OFFLINE_ONLY")
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_processor_exception_contained(self):
        def processor(job):
            raise RuntimeError("boom")

        result = self.jobs.process_once(processor)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.failure_code, "PROCESSOR_ERROR")
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_forbidden_pkt_artifact_fails_job(self):
        def processor(job):
            return ProcessorOutcome(True, {}, artifact=ArtifactInput("lab.pkt", b"not really a pkt", "application/octet-stream"))

        result = self.jobs.process_once(processor)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.failure_code, "ARTIFACT_FORMAT_NOT_AUTHORIZED")
        self.assertEqual(self.h.services.artifacts.list(self.user.id), [])
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)


class TestRecovery(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("recover@example.com")
        self.jobs = self.h.services.jobs
        self.credits = self.h.services.credits
        self.job = self.jobs.create(self.user.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "rec-1")
        self.jobs.claim_next()

    def test_requeue_expired_lease(self):
        with self.h.services.db.transaction() as connection:
            connection.execute("UPDATE jobs SET lease_expires_at = '2000-01-01T00:00:00Z', attempts = 1 WHERE id = ?", (self.job.id,))
        result = self.jobs.recover_expired()
        self.assertIn(self.job.id, result["requeued"])
        self.assertEqual(self.jobs.get(self.user.id, self.job.id).status, "queued")
        self.assertEqual(self.credits.balance(self.user.id).balance, 90)

    def test_fail_after_max_attempts(self):
        with self.h.services.db.transaction() as connection:
            connection.execute(
                "UPDATE jobs SET lease_expires_at = '2000-01-01T00:00:00Z', attempts = ? WHERE id = ?",
                (self.h.settings.job_max_attempts, self.job.id),
            )
        result = self.jobs.recover_expired()
        self.assertIn(self.job.id, result["failed"])
        self.assertEqual(self.jobs.get(self.user.id, self.job.id).status, "failed")
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_recovery_idempotent(self):
        with self.h.services.db.transaction() as connection:
            connection.execute("UPDATE jobs SET lease_expires_at = '2000-01-01T00:00:00Z', attempts = ? WHERE id = ?", (self.h.settings.job_max_attempts, self.job.id))
        first = self.jobs.recover_expired()
        second = self.jobs.recover_expired()
        self.assertEqual(len(first["failed"]), 1)
        self.assertEqual(second["failed"], [])
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)
        refunds = [entry for entry in self.credits.ledger(self.user.id) if entry.type in ("refund", "expire")]
        self.assertEqual(len(refunds), 1)

    def test_reconcile_completed(self):
        with self.h.services.db.transaction() as connection:
            connection.execute("UPDATE jobs SET status = 'completed' WHERE id = ?", (self.job.id,))
        result = self.jobs.reconcile()
        self.assertEqual(result["committed"], 1)
        self.assertEqual(self.credits.reservation(self.job.reservation_id).status, "consumed")

    def test_reconcile_closed(self):
        with self.h.services.db.transaction() as connection:
            connection.execute("UPDATE jobs SET status = 'failed' WHERE id = ?", (self.job.id,))
        result = self.jobs.reconcile()
        self.assertEqual(result["released"], 1)
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)


if __name__ == "__main__":
    unittest.main()
