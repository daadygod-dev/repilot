"""Resource limits for untrusted inputs.

Limits are conservative defaults, not performance targets. They can be
overridden by constructing a different Limits instance in code.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Limits:
    # IR document
    max_ir_bytes: int = 5_000_000
    max_ir_devices: int = 1000
    max_ir_interfaces: int = 10_000
    max_ir_links: int = 4000
    max_ir_segments: int = 1000
    max_ir_services: int = 5000
    # Natural-language request
    max_request_chars: int = 100_000
    max_requested_devices: int = 500


DEFAULT_LIMITS = Limits()
