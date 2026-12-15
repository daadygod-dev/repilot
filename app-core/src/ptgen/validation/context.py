"""Inputs shared by validation rules.

Optional evidence (catalogue, entitlements, trunk policies, capacities,
interface areas, configuration plan) is explicit. A rule that needs missing
evidence reports SKIP, never PASS.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..catalogue import DeviceCatalogue
from ..config.generator import ConfigurationPlan
from ..networking.vlan import TrunkPolicy
from ..topology.engine import TopologyEngine
from ..topology.model import Topology


@dataclass
class ValidationContext:
    ir: dict
    topology: Topology
    catalogue: DeviceCatalogue | None = None
    entitlements: set[str] | None = None
    trunk_policies: list[TrunkPolicy] | None = None
    interface_capacities: dict[str, int] | None = None
    interface_areas: dict[str, str] | None = None
    ospf_adjacencies: tuple[tuple[str, str], ...] = ()
    stp_evidence: bool = False
    configuration_plan: ConfigurationPlan | None = None
    target_versions: set[str] | None = None

    @property
    def engine(self) -> TopologyEngine:
        return TopologyEngine(self.topology)

    @classmethod
    def from_ir(cls, ir: dict, **overrides) -> "ValidationContext":
        topology = Topology.from_ir(ir)
        return cls(ir=ir, topology=topology, **overrides)
