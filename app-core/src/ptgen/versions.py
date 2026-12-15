"""Version objects for Packet Tracer, the knowledge base, and templates."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .errors import EngineeringError, PTGenError

_EXACT = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


@dataclass(frozen=True, order=True)
class PacketTracerVersion:
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> "PacketTracerVersion":
        if not isinstance(text, str) or not _EXACT.match(text.strip()):
            raise EngineeringError(
                "VERSION_INVALID",
                f"Exact Packet Tracer version MAJOR.MINOR.PATCH required, got {text!r}",
                details={"value": str(text)},
            )
        major, minor, patch = (int(part) for part in text.strip().split("."))
        return cls(major, minor, patch)

    @property
    def family(self) -> str:
        return f"{self.major}.x"

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


def is_exact_version(text: str) -> bool:
    return isinstance(text, str) and bool(_EXACT.match(text.strip()))


@dataclass(frozen=True)
class KnowledgeBaseVersion:
    version: str
    source: str = "manifest.yaml"


def read_knowledge_base_version(root: str | Path | None = None) -> KnowledgeBaseVersion:
    from .paths import knowledge_base_root

    base = Path(root) if root is not None else knowledge_base_root()
    manifest = base / "manifest.yaml"
    if not manifest.exists():
        raise PTGenError("KB_VERSION_UNAVAILABLE", f"Knowledge-base manifest not found at {manifest}")
    data = safe_load(manifest)
    version = ((data or {}).get("knowledge_base") or {}).get("version")
    if not version:
        raise PTGenError("KB_VERSION_UNAVAILABLE", "Knowledge-base manifest has no version")
    return KnowledgeBaseVersion(str(version), str(manifest))


def read_target_versions(root: str | Path | None = None) -> set[str]:
    from .paths import knowledge_base_root

    base = Path(root) if root is not None else knowledge_base_root()
    path = base / "compatibility" / "version-matrix.yaml"
    if not path.exists():
        return set()
    data = safe_load(path) or {}
    return {str(row["version"]) for row in data.get("packet_tracer_versions") or [] if row.get("version")}


def safe_load(path: Path):
    from .security import safe_yaml_load

    return safe_yaml_load(path.read_text(encoding="utf-8"))


TEMPLATE_VERSIONS = {
    "router": "1.0.0",
    "switch": "1.0.0",
    "multilayer_switch": "1.0.0",
    "pc": "1.0.0",
    "laptop": "1.0.0",
    "server": "1.0.0",
    "access_point": "1.0.0",
    "wireless_router": "1.0.0",
}


def template_version(role: str) -> str:
    return TEMPLATE_VERSIONS.get(role, "0.0.0")


def assert_compatible(exact: str, known: set[str]) -> PacketTracerVersion:
    """Raise unless exact is a known exact release. Never downgrade to a family match."""
    version = PacketTracerVersion.parse(exact)
    if known and str(version) not in known:
        raise PTGenError(
            "VERSION_NOT_IN_MATRIX",
            f"Packet Tracer {version} is not a recorded target version",
            details={"known": sorted(known)},
        )
    return version
