"""Device capability gateway.

The only source of device capability is the knowledge base. A model or
interface that is not evidenced there is unknown, and unknown is never
silently treated as supported.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .paths import knowledge_base_root


@dataclass(frozen=True)
class DeviceCatalogueRecord:
    device_id: str
    display_name: str
    category: str
    compatibility_status: str
    interfaces: tuple[dict[str, Any], ...]
    modules: tuple[str, ...]
    features: tuple[dict[str, Any], ...]
    source_ids: tuple[str, ...]
    presence: dict[str, Any] | None = None
    notes: str | None = None

    @property
    def interface_inventory_known(self) -> bool:
        return bool(self.interfaces)

    def interface_names(self) -> set[str] | None:
        """Return known interface names, or None when the inventory is unknown."""
        if not self.interfaces:
            return None
        return {str(item.get("name")) for item in self.interfaces if item.get("name")}


class DeviceCatalogue:
    """Read-only view of the knowledge-base device catalogue."""

    def __init__(self, records: dict[str, DeviceCatalogueRecord]) -> None:
        self._records = dict(records)

    @classmethod
    def load(cls, root: Path | None = None) -> "DeviceCatalogue":
        base = (root or knowledge_base_root()) / "devices" / "catalogue"
        records: dict[str, DeviceCatalogueRecord] = {}
        if not base.is_dir():
            return cls(records)
        for path in sorted(base.glob("*.yaml")):
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
            items = data if isinstance(data, list) else [data]
            for item in items:
                if not isinstance(item, dict) or "device_id" not in item:
                    continue
                record = DeviceCatalogueRecord(
                    device_id=item["device_id"],
                    display_name=item.get("display_name", ""),
                    category=item.get("category", "other"),
                    compatibility_status=item.get("compatibility_status", "unknown"),
                    interfaces=tuple(item.get("interfaces") or ()),
                    modules=tuple(item.get("modules") or ()),
                    features=tuple(item.get("features") or ()),
                    source_ids=tuple(item.get("source_ids") or ()),
                    presence=item.get("presence"),
                    notes=item.get("notes"),
                )
                records[record.device_id] = record
        return cls(records)

    def get(self, device_id: str) -> DeviceCatalogueRecord | None:
        return self._records.get(device_id)

    def all(self) -> tuple[DeviceCatalogueRecord, ...]:
        return tuple(self._records.values())

    def __len__(self) -> int:
        return len(self._records)
