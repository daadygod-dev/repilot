"""Security: path containment, redaction, safe YAML, source hygiene, deps."""
from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

import yaml

from ptgen.errors import PTGenError
from ptgen.paths import knowledge_base_root  # noqa: F401 - ensures path resolution works
from ptgen.security import contains_secret, ensure_within_root, redact_secrets, safe_yaml_load

SRC = Path(__file__).resolve().parents[1] / "src" / "ptgen"


class TestPathContainment(unittest.TestCase):
    def test_inside(self):
        root = Path(tempfile.gettempdir())
        target = ensure_within_root(root, "sub/child.txt")
        self.assertTrue(str(target).startswith(str(root.resolve())))

    def test_parent_traversal(self):
        with self.assertRaises(PTGenError) as caught:
            ensure_within_root(tempfile.gettempdir(), "../../../../Windows/System32")
        self.assertEqual(caught.exception.code, "PATH_OUTSIDE_ROOT")

    def test_absolute_outside(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            root.mkdir()
            outside = (Path(directory) / "outside.txt").resolve()
            self.assertTrue(outside.is_absolute())
            with self.assertRaises(PTGenError) as caught:
                ensure_within_root(root, outside)
            self.assertEqual(caught.exception.code, "PATH_OUTSIDE_ROOT")

    def test_root_itself(self):
        root = Path(tempfile.gettempdir())
        self.assertEqual(ensure_within_root(root, "."), root.resolve())


class TestRedaction(unittest.TestCase):
    def test_password(self):
        self.assertEqual(redact_secrets("password=hunter2"), "password=<redacted>")

    def test_api_key(self):
        self.assertNotIn("abcdef", redact_secrets("api_key: abcdef"))

    def test_token(self):
        self.assertNotIn("tok123", redact_secrets("token: tok123"))

    def test_plain_text_unchanged(self):
        self.assertEqual(redact_secrets("interface G0/0"), "interface G0/0")

    def test_contains_secret(self):
        self.assertTrue(contains_secret("secret: xyz"))
        self.assertFalse(contains_secret("no credentials here"))


class TestSafeYaml(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(safe_yaml_load("a: 1"), {"a": 1})

    def test_python_tag_rejected(self):
        with self.assertRaises(yaml.YAMLError):
            safe_yaml_load("!!python/object/apply:os.system ['echo hacked']")


class TestSourceHygiene(unittest.TestCase):
    FORBIDDEN = (
        "eval(",
        "exec(",
        "subprocess",
        "os.system",
        "shell=True",
        "pickle.load",
        "yaml.load(",
    )

    def test_no_forbidden_constructs(self):
        offenders = []
        for path in sorted(SRC.rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for token in self.FORBIDDEN:
                if token in text:
                    offenders.append(f"{path.name}: {token}")
        self.assertEqual(offenders, [])

    def test_yaml_uses_safe_loader(self):
        for path in sorted(SRC.rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            if "yaml." in text:
                self.assertNotIn("yaml.unsafe_load", text)
                self.assertNotIn("yaml.full_load", text)

    def test_only_expected_dependencies(self):
        requirements = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8")
        names = {re.split(r"[<>=!\s]", line.strip())[0].lower() for line in requirements.splitlines() if line.strip()}
        self.assertEqual(names, {"jsonschema", "pyyaml"})


if __name__ == "__main__":
    unittest.main()
