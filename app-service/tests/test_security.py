"""Security primitives and source hygiene."""
from __future__ import annotations

import logging
import re
import unittest
from pathlib import Path

from ptgen_service.errors import AuthenticationError, ValidationError
from ptgen_service.observability import JsonFormatter
from ptgen_service.security import (
    ensure_within,
    hash_password,
    new_token,
    redact,
    safe_filename,
    sign_payload,
    token_hash,
    validate_password,
    verify_password,
    verify_signed_payload,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "ptgen_service"


class TestPasswords(unittest.TestCase):
    def test_hash_and_verify(self):
        encoded = hash_password("correct horse battery staple")
        self.assertTrue(encoded.startswith("scrypt$"))
        self.assertTrue(verify_password("correct horse battery staple", encoded))
        self.assertFalse(verify_password("wrong password value", encoded))

    def test_hash_is_salted(self):
        self.assertNotEqual(hash_password("correct horse battery staple"), hash_password("correct horse battery staple"))

    def test_policy(self):
        for value in ("short", "", "   ", "x" * 2000):
            with self.assertRaises(ValidationError):
                validate_password(value)

    def test_invalid_encoded_hash(self):
        self.assertFalse(verify_password("whatever", "not-a-hash"))
        self.assertFalse(verify_password("whatever", "scrypt$bad"))


class TestTokens(unittest.TestCase):
    def test_tokens_unique(self):
        self.assertNotEqual(new_token(), new_token())

    def test_token_hash_is_not_raw(self):
        raw = new_token()
        self.assertNotEqual(token_hash(raw), raw)
        self.assertEqual(token_hash(raw), token_hash(raw))

    def test_signed_payload_roundtrip(self):
        token = sign_payload("secret-key", "artifact|user|123")
        self.assertEqual(verify_signed_payload("secret-key", token), "artifact|user|123")

    def test_signed_payload_tamper(self):
        token = sign_payload("secret-key", "artifact|user|123")
        with self.assertRaises(AuthenticationError):
            verify_signed_payload("other-key", token)
        with self.assertRaises(AuthenticationError):
            verify_signed_payload("secret-key", token[:-1] + "0")


class TestRedaction(unittest.TestCase):
    def test_patterns(self):
        self.assertNotIn("hunter2", redact("password=hunter2"))
        self.assertNotIn("abc123", redact("token: abc123"))
        self.assertEqual(redact("interface G0/0"), "interface G0/0")


class TestFilenamesAndPaths(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(safe_filename("report.txt"), "report.txt")

    def test_traversal(self):
        for value in ("../evil.txt", "..\\evil.txt", "/etc/passwd", "a/b.txt", "..", "."):
            with self.assertRaises(ValidationError):
                safe_filename(value)

    def test_control_characters(self):
        with self.assertRaises(ValidationError):
            safe_filename("bad\nname.txt")

    def test_too_long(self):
        with self.assertRaises(ValidationError):
            safe_filename("x" * 300)

    def test_ensure_within(self):
        root = Path.cwd()
        self.assertTrue(str(ensure_within(root, "child/file.txt")).startswith(str(root.resolve())))
        with self.assertRaises(ValidationError):
            ensure_within(root, "../outside.txt")


class TestLogRedaction(unittest.TestCase):
    def test_formatter_redacts(self):
        record = logging.LogRecord("ptgen_service", logging.INFO, __file__, 1, "event", (), None)
        record.event = "test.event"
        record.correlation_id = "corr-1"
        record.details = {"password": "hunter2", "nested": {"token": "abc123"}, "note": "secret=xyz"}
        output = JsonFormatter().format(record)
        self.assertNotIn("hunter2", output)
        self.assertNotIn("abc123", output)
        self.assertNotIn("xyz", output)
        self.assertIn("test.event", output)


class TestSourceHygiene(unittest.TestCase):
    FORBIDDEN = ("eval(", "exec(", "subprocess", "os.system", "shell=True", "pickle.load", "yaml.load(")

    def test_no_forbidden_constructs(self):
        offenders = []
        for path in sorted(SRC.rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for token in self.FORBIDDEN:
                if token in text:
                    offenders.append(f"{path.name}: {token}")
        self.assertEqual(offenders, [])

    def test_only_expected_runtime_dependencies(self):
        requirements = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8")
        names = {re.split(r"[<>=!\s\[]", line.strip())[0].lower() for line in requirements.splitlines() if line.strip()}
        self.assertEqual(names, {"fastapi", "uvicorn", "psycopg"})


if __name__ == "__main__":
    unittest.main()
