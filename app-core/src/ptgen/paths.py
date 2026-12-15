"""Filesystem locations for the application and the knowledge base."""
from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    """Return the repository root (the parent of app-core)."""
    return Path(__file__).resolve().parents[3]


def knowledge_base_root() -> Path:
    """Return the knowledge-base root, overridable with PT_KB_PATH."""
    override = os.environ.get("PT_KB_PATH")
    if override:
        return Path(override).expanduser().resolve()
    return repo_root() / "knowledge-base"


def schema_path(name: str) -> Path:
    return knowledge_base_root() / "schemas" / name
