"""Concurrency: no overspending, no duplicate refunds, idempotent reset."""
from __future__ import annotations

import unittest
from concurrent.futures import ThreadPoolExecutor

from ptgen_service.errors import InsufficientCreditsError
from tests.support import ServiceTestCase


class TestConcurrentCredits(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("concurrent@example.com")
        self.credits = self.h.services.credits

    def _reserve(self, index: int) -> str | None:
        try:
            return self.credits.reserve(self.user.id, 10, f"key-{index}", f"hash-{index}").id
        except InsufficientCreditsError:
            return None

    def test_no_overspend_under_concurrency(self):
        with ThreadPoolExecutor(max_workers=10) as pool:
            results = list(pool.map(self._reserve, range(20)))
        successes = [value for value in results if value]
        self.assertEqual(len(successes), 10)
        self.assertEqual(len(set(successes)), 10)
        self.assertEqual(self.credits.balance(self.user.id).balance, 0)
        self.assertEqual(self.credits.ledger_total(self.user.id), 0)
        with self.h.services.db.read() as connection:
            negative = connection.execute("SELECT COUNT(*) AS n FROM credit_accounts WHERE balance < 0").fetchone()["n"]
            reserved = connection.execute("SELECT COUNT(*) AS n FROM credit_reservations WHERE status = 'reserved'").fetchone()["n"]
        self.assertEqual(negative, 0)
        self.assertEqual(reserved, 10)

    def test_same_idempotency_key_concurrently(self):
        def reserve_same(_: int) -> str:
            return self.credits.reserve(self.user.id, 10, "shared-key", "shared-hash").id

        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(reserve_same, range(8)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(self.credits.balance(self.user.id).balance, 90)
        with self.h.services.db.read() as connection:
            entries = connection.execute("SELECT COUNT(*) AS n FROM credit_ledger WHERE type = 'reserve'").fetchone()["n"]
        self.assertEqual(entries, 1)

    def test_concurrent_release_refunds_once(self):
        reservation = self.credits.reserve(self.user.id, 40, "release-key", "hash")

        def release(_: int):
            return self.credits.release(reservation.id)

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(release, range(8)))
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)
        with self.h.services.db.read() as connection:
            refunds = connection.execute("SELECT COUNT(*) AS n FROM credit_ledger WHERE type = 'refund'").fetchone()["n"]
        self.assertEqual(refunds, 1)

    def test_concurrent_reset_once(self):
        def reset(_: int):
            return self.credits.reset(self.user.id, 100, "2031-01").entry_id

        with ThreadPoolExecutor(max_workers=8) as pool:
            entries = list(pool.map(reset, range(8)))
        self.assertEqual(len(set(entries)), 1)
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)


if __name__ == "__main__":
    unittest.main()
