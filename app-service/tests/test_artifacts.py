"""Artifacts: private storage, ownership, tokens, integrity, retention."""
from __future__ import annotations

import time
import unittest
from pathlib import Path

from ptgen_service.errors import AuthenticationError, NotFoundError, ServiceError, ValidationError
from ptgen_service.security import sign_payload
from tests.support import ServiceHarness, ServiceTestCase


class TestArtifactStorage(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("artifact@example.com")
        self.artifacts = self.h.services.artifacts

    def test_store_and_download(self):
        artifact = self.artifacts.store(self.user.id, "report.txt", b"hello world", "text/plain")
        self.assertEqual(artifact.size_bytes, 11)
        self.assertEqual(len(artifact.sha256), 64)
        self.assertTrue((self.artifacts.root / artifact.storage_key).exists())
        token = self.artifacts.create_download_token(self.user.id, artifact.id)
        meta, data = self.artifacts.read_for_download(self.user.id, artifact.id, token.token)
        self.assertEqual(meta.id, artifact.id)
        self.assertEqual(data, b"hello world")

    def test_cross_user_denied(self):
        other = self.h.register("other@example.com")
        artifact = self.artifacts.store(self.user.id, "report.txt", b"hello")
        with self.assertRaises(NotFoundError):
            self.artifacts.get(other.id, artifact.id)
        with self.assertRaises(NotFoundError):
            self.artifacts.create_download_token(other.id, artifact.id)

    def test_forbidden_packet_tracer_extensions(self):
        for name in ("lab.pkt", "activity.pka", "bundle.pkz", "LAB.PKT"):
            with self.assertRaises(ValidationError) as caught:
                self.artifacts.store(self.user.id, name, b"content")
            self.assertEqual(caught.exception.code, "ARTIFACT_FORMAT_NOT_AUTHORIZED")

    def test_filename_traversal_rejected(self):
        with self.assertRaises(ValidationError):
            self.artifacts.store(self.user.id, "../evil.txt", b"content")

    def test_empty_content_rejected(self):
        with self.assertRaises(ValidationError):
            self.artifacts.store(self.user.id, "empty.txt", b"")

    def test_too_large(self):
        harness = ServiceHarness(max_artifact_bytes=1024)
        try:
            user = harness.register("large@example.com")
            with self.assertRaises(ValidationError):
                harness.services.artifacts.store(user.id, "big.txt", b"x" * 2000)
        finally:
            harness.cleanup()

    def test_expired_token(self):
        artifact = self.artifacts.store(self.user.id, "report.txt", b"hello")
        expired = sign_payload(self.h.settings.secret_key, f"{artifact.id}|{self.user.id}|{int(time.time()) - 1}")
        with self.assertRaises(AuthenticationError) as caught:
            self.artifacts.read_for_download(self.user.id, artifact.id, expired)
        self.assertEqual(caught.exception.code, "DOWNLOAD_TOKEN_EXPIRED")

    def test_tampered_token(self):
        artifact = self.artifacts.store(self.user.id, "report.txt", b"hello")
        token = self.artifacts.create_download_token(self.user.id, artifact.id).token
        with self.assertRaises(AuthenticationError):
            self.artifacts.read_for_download(self.user.id, artifact.id, token[:-1] + "0")

    def test_token_for_other_artifact(self):
        first = self.artifacts.store(self.user.id, "a.txt", b"a")
        second = self.artifacts.store(self.user.id, "b.txt", b"b")
        token = self.artifacts.create_download_token(self.user.id, first.id).token
        with self.assertRaises(NotFoundError):
            self.artifacts.read_for_download(self.user.id, second.id, token)

    def test_integrity_failure(self):
        artifact = self.artifacts.store(self.user.id, "report.txt", b"hello")
        target = self.artifacts.root / artifact.storage_key
        target.write_bytes(b"tampered")
        token = self.artifacts.create_download_token(self.user.id, artifact.id).token
        with self.assertRaises(ServiceError) as caught:
            self.artifacts.read_for_download(self.user.id, artifact.id, token)
        self.assertEqual(caught.exception.code, "ARTIFACT_INTEGRITY_FAILURE")

    def test_delete(self):
        artifact = self.artifacts.store(self.user.id, "report.txt", b"hello")
        path = self.artifacts.root / artifact.storage_key
        self.artifacts.delete(self.user.id, artifact.id)
        self.assertFalse(path.exists())
        with self.assertRaises(NotFoundError):
            self.artifacts.get(self.user.id, artifact.id)

    def test_purge_expired(self):
        artifact = self.artifacts.store(self.user.id, "report.txt", b"hello", retention_seconds=1)
        with self.h.services.db.transaction() as connection:
            connection.execute("UPDATE artifacts SET expires_at = '2000-01-01T00:00:00Z' WHERE id = ?", (artifact.id,))
        self.assertEqual(self.artifacts.purge_expired(), 1)
        with self.assertRaises(NotFoundError):
            self.artifacts.get(self.user.id, artifact.id)

    def test_job_ownership(self):
        other = self.h.register("jobowner@example.com")
        job = self.h.services.jobs.create(other.id, "1 PC, output pkt, Packet Tracer 9.0.1", "pkt", "art-job")
        with self.assertRaises(NotFoundError):
            self.artifacts.store(self.user.id, "report.txt", b"hello", job_id=job.id)

    def test_verify_integrity(self):
        artifact = self.artifacts.store(self.user.id, "report.txt", b"hello")
        self.assertTrue(self.artifacts.verify_integrity(self.user.id, artifact.id))
        (self.artifacts.root / artifact.storage_key).write_bytes(b"changed")
        self.assertFalse(self.artifacts.verify_integrity(self.user.id, artifact.id))


if __name__ == "__main__":
    unittest.main()
