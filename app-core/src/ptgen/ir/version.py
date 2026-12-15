"""IR version parsing and compatibility."""
from __future__ import annotations

from ..errors import Finding, Severity

SUPPORTED_MAJOR = 1
SUPPORTED_MINOR = 0


def parse_version(text: str) -> tuple[int, int]:
    if not isinstance(text, str):
        raise ValueError(f"IR version must be a string, got {type(text).__name__}")
    parts = text.split(".")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise ValueError(f"IR version must look like MAJOR.MINOR, got {text!r}")
    return int(parts[0]), int(parts[1])


def check_version(text: str) -> list[Finding]:
    """Return findings for an IR version. Empty means supported."""
    try:
        major, minor = parse_version(text)
    except ValueError as exc:
        return [Finding("IR_VERSION_INVALID", Severity.ERROR, str(exc), "/ir_version")]
    if major != SUPPORTED_MAJOR:
        return [
            Finding(
                "IR_VERSION_UNSUPPORTED",
                Severity.ERROR,
                f"IR major version {major} is not supported; this build supports {SUPPORTED_MAJOR}.x",
                "/ir_version",
                {"found": text, "supported": f"{SUPPORTED_MAJOR}.x"},
            )
        ]
    if minor > SUPPORTED_MINOR:
        return [
            Finding(
                "IR_VERSION_UNSUPPORTED",
                Severity.ERROR,
                f"IR minor version {minor} is newer than the supported {SUPPORTED_MAJOR}.{SUPPORTED_MINOR}",
                "/ir_version",
                {"found": text, "supported": f"{SUPPORTED_MAJOR}.{SUPPORTED_MINOR}"},
            )
        ]
    return []


def is_supported(text: str) -> bool:
    return not check_version(text)
