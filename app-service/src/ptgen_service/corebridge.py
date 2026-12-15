"""Bridge to the offline engineering core in ../app-core.

The service depends on the core; the core never depends on the service.
"""
from __future__ import annotations

import sys
from pathlib import Path

CORE_SRC = Path(__file__).resolve().parents[3] / "app-core" / "src"


def ensure_core_on_path() -> None:
    if CORE_SRC.is_dir() and str(CORE_SRC) not in sys.path:
        sys.path.insert(0, str(CORE_SRC))


def core_version() -> str:
    try:
        ensure_core_on_path()
        import ptgen

        return ptgen.__version__
    except Exception:  # noqa: BLE001 - version metadata is best effort
        return "unknown"


def knowledge_base_version() -> str:
    try:
        ensure_core_on_path()
        from ptgen.versions import read_knowledge_base_version

        return read_knowledge_base_version().version
    except Exception:  # noqa: BLE001
        return "unknown"


def run_offline_pipeline(text: str, generation_id: str):
    ensure_core_on_path()
    from ptgen.pipeline import run_generation_pipeline

    return run_generation_pipeline(text, generation_id=generation_id)
