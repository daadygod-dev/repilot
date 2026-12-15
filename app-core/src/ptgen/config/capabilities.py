"""Capability evidence lookup.

Every generated command is gated by an evidence status. The knowledge base is
the only authority; anything it does not evidence is unknown.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import yaml

from ..paths import knowledge_base_root


@dataclass(frozen=True)
class CapabilityEvidence:
    key: str
    capability_id: str | None
    status: str
    source_ids: tuple[str, ...] = ()
    limitations: str = ""

    @property
    def allows_generation(self) -> bool:
        return self.status in ("verified", "documented")

    @property
    def requires_disclosure(self) -> bool:
        return self.status == "documented"


class CapabilityProvider(Protocol):
    def get(self, key: str) -> CapabilityEvidence: ...


FEATURE_MAP: dict[str, str] = {
    "switching.vlan": "CAP-VLAN-TRUNK",
    "switching.trunk": "CAP-VLAN-TRUNK",
    "switching.stp": "CAP-STP",
    "routing.static": "CAP-STATIC-ROUTING",
    "routing.ospf": "CAP-OSPF",
    "routing.eigrp": "CAP-EIGRP",
    "routing.rip": "CAP-RIP",
    "routing.bgp": "CAP-BGP",
    "services.dhcp": "CAP-DHCP",
    "services.dns": "CAP-DNS",
    "services.nat": "CAP-NAT",
    "security.acl": "CAP-ACL",
    "wireless.ssid": "CAP-WIRELESS",
    "addressing.ipv6": "CAP-IPV6",
    "extensibility.ipc": "CAP-EXAPP-IPC",
    "file.pkt": "CAP-PKT-SAVE",
    "file.pka": "CAP-PKA-ACTIVITY-FILE",
}


class KnowledgeBaseCapabilities:
    """Capability provider backed by the knowledge-base evidence records."""

    def __init__(self, records: dict[str, dict] | None = None, kb_root: Path | None = None) -> None:
        self.knowledge_base_version: str | None = None
        try:
            from ..versions import read_knowledge_base_version

            self.knowledge_base_version = read_knowledge_base_version(kb_root).version
        except Exception:  # noqa: BLE001 - version metadata is best effort
            self.knowledge_base_version = None
        if records is None:
            records = {}
            path = (kb_root or knowledge_base_root()) / "compatibility" / "pt-9.0.1-capability-records.yaml"
            if path.exists():
                data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
                for record in data.get("records") or []:
                    if record.get("capability_id"):
                        records[record["capability_id"]] = record
        self._records = records

    def get(self, key: str) -> CapabilityEvidence:
        capability_id = FEATURE_MAP.get(key)
        record = self._records.get(capability_id) if capability_id else None
        if record is None:
            return CapabilityEvidence(key=key, capability_id=capability_id, status="unknown")
        return CapabilityEvidence(
            key=key,
            capability_id=capability_id,
            status=record.get("evidence_status", "unknown"),
            source_ids=tuple(record.get("evidence_sources") or ()),
            limitations=record.get("known_limitations", ""),
        )


class StaticCapabilities:
    """Test double: explicit statuses supplied by a caller."""

    def __init__(self, statuses: dict[str, str], source_ids: tuple[str, ...] = ()) -> None:
        self._statuses = dict(statuses)
        self._source_ids = source_ids

    def get(self, key: str) -> CapabilityEvidence:
        return CapabilityEvidence(
            key=key,
            capability_id=FEATURE_MAP.get(key),
            status=self._statuses.get(key, "unknown"),
            source_ids=self._source_ids,
        )
