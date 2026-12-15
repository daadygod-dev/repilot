"""Health registry and rate limiter."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ptgen_service.db import Database
from ptgen_service.observability import HealthRegistry
from ptgen_service.ratelimit import RateLimiter


class TestHealthRegistry(unittest.TestCase):
    def test_ready(self):
        registry = HealthRegistry()
        registry.register("db", lambda: True)
        registry.register("storage", lambda: True)
        state = registry.readiness()
        self.assertTrue(state["ready"])
        self.assertEqual(set(state["checks"]), {"db", "storage"})

    def test_not_ready(self):
        registry = HealthRegistry()
        registry.register("db", lambda: False)
        self.assertFalse(registry.readiness()["ready"])

    def test_exception_is_not_ready(self):
        registry = HealthRegistry()

        def boom():
            raise RuntimeError("down")

        registry.register("db", boom)
        state = registry.readiness()
        self.assertFalse(state["ready"])
        self.assertEqual(state["checks"]["db"]["error"], "RuntimeError")


class TestRateLimiter(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.temp.name) / "rate.db")
        self.db.migrate()
        self.limiter = RateLimiter(self.db)

    def tearDown(self):
        self.temp.cleanup()

    def test_allows_under_limit(self):
        self.assertIsNone(self.limiter.hit("k", 3, 60, now=1000))
        self.assertIsNone(self.limiter.hit("k", 3, 60, now=1001))
        self.assertIsNone(self.limiter.hit("k", 3, 60, now=1002))

    def test_blocks_over_limit(self):
        for offset in range(3):
            self.limiter.hit("k", 3, 60, now=1000 + offset)
        retry = self.limiter.hit("k", 3, 60, now=1003)
        self.assertIsNotNone(retry)
        self.assertGreater(retry, 0)

    def test_window_resets(self):
        for offset in range(3):
            self.limiter.hit("k", 3, 60, now=1000 + offset)
        self.assertIsNone(self.limiter.hit("k", 3, 60, now=1060))

    def test_keys_are_independent(self):
        for offset in range(3):
            self.limiter.hit("a", 3, 60, now=1000 + offset)
        self.assertIsNone(self.limiter.hit("b", 3, 60, now=1003))

    def test_cleanup(self):
        self.limiter.hit("k", 3, 60, now=1000)
        self.assertEqual(self.limiter.cleanup(older_than_epoch=2000), 1)


if __name__ == "__main__":
    unittest.main()
