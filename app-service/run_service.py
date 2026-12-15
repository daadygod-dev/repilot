#!/usr/bin/env python3
"""Launch the ptgen service with uvicorn."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import uvicorn  # noqa: E402

from ptgen_service.api import create_app  # noqa: E402
from ptgen_service.config import Settings  # noqa: E402
from ptgen_service.services import build_services  # noqa: E402

settings = Settings.from_env()
app = create_app(build_services(settings))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
