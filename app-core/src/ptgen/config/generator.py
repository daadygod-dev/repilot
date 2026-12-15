"""Configuration plan generation with explicit capability gating."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..errors import EngineeringError, Finding, Severity
from ..networking.acl import Acl, parse_acl_rule, validate_acl
from ..topology.model import Topology
from ..security import unsafe_line_reason, valid_hostname
from ..versions import template_version
from .capabilities import CapabilityProvider, KnowledgeBaseCapabilities
from .completeness import check_completeness
from .templates import device_intents


@dataclass
class ConfigLine:
    text: str
    capability: str
    evidence_status: str
    kind: str = "cli"
    disclosure: str | None = None

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "capability": self.capability,
            "evidence_status": self.evidence_status,
            "kind": self.kind,
            "disclosure": self.disclosure,
        }


@dataclass
class ConfigSection:
    section_id: str
    device_id: str
    title: str
    lines: list[ConfigLine] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "section_id": self.section_id,
            "device_id": self.device_id,
            "title": self.title,
            "lines": [line.to_dict() for line in self.lines],
            "findings": [finding.to_dict() for finding in self.findings],
        }


@dataclass
class ConfigurationPlan:
    sections: list[ConfigSection] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    disclosures: list[str] = field(default_factory=list)
    source_status: dict[str, str] = field(default_factory=dict)
    template_versions: dict[str, str] = field(default_factory=dict)
    knowledge_base_version: str | None = None

    @property
    def errors(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity is Severity.WARNING]

    @property
    def ok(self) -> bool:
        return not self.errors

    def section(self, device_id: str) -> ConfigSection | None:
        for section in self.sections:
            if section.device_id == device_id:
                return section
        return None

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "sections": [section.to_dict() for section in self.sections],
            "findings": [finding.to_dict() for finding in self.findings],
            "disclosures": list(self.disclosures),
            "source_status": dict(self.source_status),
            "template_versions": dict(self.template_versions),
            "knowledge_base_version": self.knowledge_base_version,
        }


def _validate_acl(ir: dict, acl_id: str) -> tuple[list[Finding], bool]:
    """Parse and validate one IR ACL. Returns (findings, blocked)."""
    acl_data = next(
        (acl for acl in (ir.get("services") or {}).get("acls") or [] if acl.get("acl_id") == acl_id),
        None,
    )
    if acl_data is None:
        return [], False
    rules = []
    for sequence, text in enumerate(acl_data.get("rules") or [], start=10):
        try:
            rules.append(parse_acl_rule(text, sequence))
        except EngineeringError as exc:
            return [exc.finding], True
    acl = Acl(
        acl_id=acl_id,
        device_id=acl_data.get("device_id", ""),
        acl_type=acl_data.get("type", "extended"),
        rules=tuple(rules),
        direction=acl_data.get("direction"),
        application_interface_id=acl_data.get("application_interface_id"),
    )
    findings = validate_acl(acl)
    return findings, any(finding.severity is Severity.ERROR for finding in findings)


class ConfigurationGenerator:
    def __init__(self, capabilities: CapabilityProvider | None = None) -> None:
        self.capabilities = capabilities or KnowledgeBaseCapabilities()

    def generate(self, ir: dict) -> ConfigurationPlan:
        topology = Topology.from_ir(ir)
        plan = ConfigurationPlan(knowledge_base_version=getattr(self.capabilities, "knowledge_base_version", None))
        disclosures: set[str] = set()

        for device in topology.devices.values():
            plan.template_versions[device.role] = template_version(device.role)
            section = ConfigSection(section_id=f"CFG-{device.id}", device_id=device.id, title=f"Configuration for {device.display_name}")
            intents = device_intents(device, ir)
            for intent in intents:
                evidence = self.capabilities.get(intent.capability)
                if not evidence.allows_generation:
                    severity = Severity.ERROR
                    finding = Finding(
                        "CONFIG_CAPABILITY_UNVERIFIED" if evidence.status != "unsupported" else "CONFIG_CAPABILITY_UNSUPPORTED",
                        severity,
                        f"{intent.key} on {device.id}: capability {intent.capability} is {evidence.status}; no command generated",
                        f"/devices/{device.id}",
                        {"capability": intent.capability, "status": evidence.status, "source_object": intent.source_object},
                    )
                    section.findings.append(finding)
                    plan.findings.append(finding)
                    plan.source_status[intent.source_object] = "blocked"
                    continue
                if evidence.requires_disclosure:
                    message = (
                        f"{intent.capability} is documented but not verified in Packet Tracer "
                        f"({', '.join(evidence.source_ids) or 'no source'}). Generated lines require acceptance testing."
                    )
                    disclosures.add(message)
                    section.findings.append(Finding("CONFIG_CAPABILITY_DOCUMENTED", Severity.WARNING, message, f"/devices/{device.id}"))
                if intent.disclosure:
                    disclosures.add(intent.disclosure)
                    section.findings.append(Finding("CONFIG_DISCLOSURE", Severity.WARNING, intent.disclosure, f"/devices/{device.id}"))
                if intent.key == "security.acl":
                    acl_findings, blocked = _validate_acl(ir, intent.source_object.split(":", 1)[1])
                    for finding in acl_findings:
                        if finding.severity in (Severity.ERROR, Severity.WARNING):
                            section.findings.append(finding)
                            plan.findings.append(finding)
                    if blocked:
                        plan.source_status[intent.source_object] = "blocked"
                        continue
                unsafe = False
                if intent.key == "base.hostname":
                    hostname = intent.lines[0].removeprefix("hostname ") if intent.lines else ""
                    if not valid_hostname(hostname):
                        finding = Finding(
                            "CONFIG_HOSTNAME_INVALID",
                            Severity.ERROR,
                            f"Hostname {hostname!r} on {device.id} is not a valid IOS hostname",
                            f"/devices/{device.id}",
                        )
                        section.findings.append(finding)
                        plan.findings.append(finding)
                        plan.source_status[intent.source_object] = "blocked"
                        continue
                for line in intent.lines:
                    reason = unsafe_line_reason(line)
                    if reason:
                        finding = Finding(
                            "CONFIG_LINE_UNSAFE",
                            Severity.ERROR,
                            f"{intent.key} on {device.id}: generated line rejected ({reason})",
                            f"/devices/{device.id}",
                        )
                        section.findings.append(finding)
                        plan.findings.append(finding)
                        plan.source_status[intent.source_object] = "blocked"
                        unsafe = True
                        break
                if unsafe:
                    continue
                for line in intent.lines:
                    section.lines.append(
                        ConfigLine(
                            text=line,
                            capability=intent.capability,
                            evidence_status=evidence.status,
                            kind=intent.kind,
                            disclosure=intent.disclosure,
                        )
                    )
                plan.source_status[intent.source_object] = "emitted"
            plan.sections.append(section)

        plan.disclosures = sorted(disclosures)
        plan.findings.extend(check_completeness(ir, plan))
        return plan
