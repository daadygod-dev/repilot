"""Security helpers: path containment, secret redaction, safe YAML."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from .errors import PTGenError

_SECRET_PATTERN = re.compile(
    r"(?i)\b(password|passwd|secret|token|api[_-]?key|authorization|credential)\b(\s*[:=]\s*)(\S+)"
)

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HOSTNAME = re.compile(r"^[A-Za-z0-9_.-]{1,63}$")


def unsafe_line_reason(text: str) -> str | None:
    """Return why a generated configuration line is unsafe, or None."""
    if "\n" in text or "\r" in text:
        return "line contains a newline"
    if _CONTROL_CHARS.search(text):
        return "line contains a control character"
    return None


def valid_hostname(text: str) -> bool:
    return bool(_HOSTNAME.match(text))


def ensure_within_root(root: str | Path, candidate: str | Path) -> Path:
    """Resolve candidate and require it to stay inside root.

    Handles '..', absolute paths, and symlinks (via resolve()).
    """
    root_path = Path(root).resolve()
    raw = Path(candidate)
    target = (raw if raw.is_absolute() else root_path / raw).resolve()
    try:
        target.relative_to(root_path)
    except ValueError as exc:
        raise PTGenError(
            "PATH_OUTSIDE_ROOT",
            f"Path {candidate!r} escapes root {str(root_path)!r}",
            details={"root": str(root_path), "target": str(target)},
        ) from exc
    return target


def redact_secrets(text: str) -> str:
    """Remove secret-looking values from log or diagnostic text."""
    return _SECRET_PATTERN.sub(r"\1\2<redacted>", str(text))


def contains_secret(text: str) -> bool:
    return bool(_SECRET_PATTERN.search(str(text)))


def safe_yaml_load(text: str):
    """Load YAML with the safe loader only. Never constructs Python objects."""
    return yaml.safe_load(text)
