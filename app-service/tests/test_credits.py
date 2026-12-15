"""Credit ledger: reservations, commit, release, refund, reset, expiry."""
from __future__ import annotations

import unittest

from ptgen_service.errors import ConflictError, InsufficientCreditsError, NotFoundError, ValidationError
from tests.support import ServiceTestCase


class TestCreditLedger(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("credits@example.com")
        self.credits = self.h.services.credits

    def test_initial_balance(self):
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_reserve_and_commit(self):
        reservation = self.credits.reserve(self.user.id, 30, "k1", "h1")
        self.assertEqual(reservation.status, "reserved")
        self.assertEqual(self.credits.balance(self.user.id).balance, 70)
        self.assertEqual(self.credits.balance(self.user.id).active_holds, 30)
        committed = self.credits.commit(reservation.id, user_id=self.user.id)
        self.assertEqual(committed.status, "consumed")
        self.assertEqual(self.credits.balance(self.user.id).balance, 70)
        self.assertEqual(self.credits.balance(self.user.id).active_holds, 0)
        consume = [entry for entry in self.credits.ledger(self.user.id) if entry.type == "consume"]
        self.assertEqual(len(consume), 1)
        self.assertEqual(consume[0].amount, 0)
        self.assertEqual(consume[0].balance_after, 70)
        self.assertEqual(consume[0].period_id, self.credits.balance(self.user.id).period_id)
        self.assertEqual(self.credits.commit(reservation.id).status, "consumed")
        self.assertEqual(
            len([entry for entry in self.credits.ledger(self.user.id) if entry.type == "consume"]),
            1,
        )

    def test_release_refunds_once(self):
        reservation = self.credits.reserve(self.user.id, 30, "k2", "h2")
        first = self.credits.release(reservation.id, "failed", user_id=self.user.id)
        second = self.credits.release(reservation.id, "failed", user_id=self.user.id)
        self.assertEqual(first.status, "released")
        self.assertEqual(second.status, "released")
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)
        refunds = [entry for entry in self.credits.ledger(self.user.id) if entry.type == "refund"]
        self.assertEqual(len(refunds), 1)

    def test_release_after_commit_conflicts(self):
        reservation = self.credits.reserve(self.user.id, 10, "k3", "h3")
        self.credits.commit(reservation.id)
        with self.assertRaises(ConflictError):
            self.credits.release(reservation.id)

    def test_insufficient_credits(self):
        with self.assertRaises(InsufficientCreditsError):
            self.credits.reserve(self.user.id, 500, "k4", "h4")
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)
        with self.h.services.db.read() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) AS n FROM credit_reservations").fetchone()["n"], 0)

    def test_idempotent_reserve(self):
        first = self.credits.reserve(self.user.id, 10, "same", "hash")
        second = self.credits.reserve(self.user.id, 10, "same", "hash")
        self.assertEqual(first.id, second.id)
        self.assertEqual(self.credits.balance(self.user.id).balance, 90)
        reserves = [entry for entry in self.credits.ledger(self.user.id) if entry.type == "reserve"]
        self.assertEqual(len(reserves), 1)

    def test_idempotency_conflict(self):
        self.credits.reserve(self.user.id, 10, "same", "hash-1")
        with self.assertRaises(ConflictError):
            self.credits.reserve(self.user.id, 10, "same", "hash-2")

    def test_adjust(self):
        self.credits.adjust(self.user.id, 20, "a1", "bonus")
        self.assertEqual(self.credits.balance(self.user.id).balance, 120)
        self.credits.adjust(self.user.id, -20, "a2", "correction")
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_adjust_cannot_go_negative(self):
        before = self.credits.ledger(self.user.id)
        with self.assertRaises(ValidationError) as caught:
            self.credits.adjust(self.user.id, -200, "a3", "too much")
        self.assertEqual(caught.exception.code, "ADJUSTMENT_INVALID")
        self.assertEqual(caught.exception.status_code, 422)
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)
        self.assertEqual(self.credits.ledger(self.user.id), before)
        # An exact-zero adjustment is valid; replay must precede validation.
        first = self.credits.adjust(self.user.id, -100, "a3", "empty balance")
        replay = self.credits.adjust(self.user.id, -100, "a3", "empty balance")
        self.assertEqual(replay.entry_id, first.entry_id)
        self.assertEqual(self.credits.balance(self.user.id).balance, 0)
        self.assertEqual(self.credits.ledger_total(self.user.id), 0)

    def test_manual_refund_idempotent(self):
        first = self.credits.refund(self.user.id, 15, "r1", "goodwill")
        second = self.credits.refund(self.user.id, 15, "r1", "goodwill")
        self.assertEqual(first.entry_id, second.entry_id)
        self.assertEqual(self.credits.balance(self.user.id).balance, 115)

    def test_reset_idempotent(self):
        period = self.credits.balance(self.user.id).period_id
        first = self.credits.reset(self.user.id, 100, period)
        second = self.credits.reset(self.user.id, 100, period)
        self.assertEqual(first.entry_id, second.entry_id)
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_reset_preserves_holds(self):
        self.credits.reserve(self.user.id, 30, "hold", "hash")
        entry = self.credits.reset(self.user.id, 100, "2030-01")
        self.assertEqual(self.credits.balance(self.user.id).balance, 70)
        self.assertEqual(entry.balance_after, 70)

    def test_reset_hold_exceeds_allowance(self):
        self.credits.reserve(self.user.id, 30, "hold2", "hash")
        with self.assertRaises(ConflictError):
            self.credits.reset(self.user.id, 20, "2030-02")

    def test_reset_new_allowance_delta(self):
        self.credits.reset(self.user.id, 50, "2030-03")
        self.assertEqual(self.credits.balance(self.user.id).balance, 50)

    def test_expire_reservations(self):
        reservation = self.credits.reserve(self.user.id, 20, "exp", "hash")
        with self.h.services.db.transaction() as connection:
            connection.execute("UPDATE credit_reservations SET expires_at = '2000-01-01T00:00:00Z' WHERE id = ?", (reservation.id,))
        expired = self.credits.expire_reservations()
        self.assertIn(reservation.id, expired)
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)
        self.assertEqual(self.credits.reservation(reservation.id).status, "expired")
        # A later release must not refund again.
        self.credits.release(reservation.id)
        self.assertEqual(self.credits.balance(self.user.id).balance, 100)

    def test_ledger_matches_balance(self):
        self.credits.reserve(self.user.id, 25, "l1", "hash")
        self.credits.adjust(self.user.id, 5, "l2", "test")
        self.assertEqual(self.credits.ledger_total(self.user.id), self.credits.balance(self.user.id).balance)

    def test_unknown_account(self):
        other = self.h.register("noaccount@example.com", provision=False, verify=False)
        with self.assertRaises(NotFoundError):
            self.credits.balance(other.id)
        with self.assertRaises(NotFoundError):
            self.credits.reserve(other.id, 1, "x", "y")


if __name__ == "__main__":
    unittest.main()
