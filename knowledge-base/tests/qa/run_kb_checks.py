#!/usr/bin/env python3
"""Knowledge-base QA runner.

Executes structural checks over the knowledge base and a small set of
reference validators against fixtures. It does NOT execute Packet Tracer and
does not prove any Packet Tracer behavior.

Usage:
    python tests/qa/run_kb_checks.py
    python tests/qa/run_kb_checks.py --write-report docs/test-report.md
    python tests/qa/run_kb_checks.py --verbose
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import platform
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    print("PyYAML is required: pip install pyyaml", file=sys.stderr)
    raise

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    Draft202012Validator = None

ROOT = Path(__file__).resolve().parents[2]

TOP_LEVEL_DIRS = (
    "docs/", "skills/", "guides/", "validations/", "devices/",
    "compatibility/", "schemas/", "commercial/", "sources/", "tests/",
)

REQUIRED_SKILLS = {
    "requirements-analysis": "skills/requirements-analysis",
    "topology-design": "skills/topology-design",
    "ip-addressing": "skills/ip-addressing",
    "device-selection": "skills/device-selection",
    "vlan-design": "skills/vlan-design",
    "trunking": "skills/trunking",
    "static-routing": "skills/static-routing",
    "ospf": "skills/ospf",
    "dhcp": "skills/dhcp",
    "nat-pat": "skills/nat-pat",
    "acl": "skills/acl",
    "wireless": "skills/wireless",
    "configuration-generation": "skills/configuration-generation",
    "packet-tracer-compatibility": "skills/packet-tracer-compatibility",
    "export-readiness": "skills/export-readiness",
}

REQUIRED_CREDIT_COVERAGE = {
    "reservation", "exhaustion", "concurrency", "idempotency_replay",
    "idempotency_conflict", "finalize_success", "refund_failure",
    "refund_once", "reset_idempotent", "reset_holds", "ledger_immutable",
    "entitlement_order", "server_trust",
}

STATUS_VOCAB = {"verified", "documented", "unsupported", "unknown", "not_tested"}

BACKTICK_RE = re.compile(r"`([^`\n]+)`")
RULE_HEADING_RE = re.compile(r"^#\s+([A-Z]{2,4}-\d{3})\b", re.MULTILINE)
SOURCE_ID_RE = re.compile(r"\bSRC-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}\b")


@dataclass
class Check:
    check_id: str
    name: str
    status: str = "PASS"
    details: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    def fail(self, message: str) -> None:
        self.status = "FAIL"
        self.details.append(message)

    def as_dict(self) -> dict:
        return {
            "id": self.check_id,
            "name": self.name,
            "status": self.status,
            "counts": self.counts,
            "details": self.details,
        }


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def iter_files(*suffixes: str):
    for path in sorted(ROOT.rglob("*")):
        if path.is_file() and path.suffix.lower() in suffixes:
            yield path


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def frontmatter(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not match:
        return None
    return yaml.safe_load(match.group(1))


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys."""

    def construct_mapping(self, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in mapping:
                raise ValueError(f"duplicate key {key!r} at line {key_node.start_mark.line + 1}")
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def find_key(node, key: str):
    if isinstance(node, dict):
        for k, value in node.items():
            if k == key:
                yield node
            yield from find_key(value, key)
    elif isinstance(node, list):
        for item in node:
            yield from find_key(item, key)


# ---------------------------------------------------------------------------
# Structural checks
# ---------------------------------------------------------------------------

def check_json_validity() -> Check:
    check = Check("QA-01", "JSON files parse")
    files = list(iter_files(".json"))
    for path in files:
        try:
            read_json(path)
        except Exception as exc:
            check.fail(f"{rel(path)}: {exc}")
    check.counts["files"] = len(files)
    return check


def check_yaml_validity() -> Check:
    check = Check("QA-02", "YAML files parse")
    files = list(iter_files(".yaml", ".yml"))
    for path in files:
        try:
            read_yaml(path)
        except Exception as exc:
            check.fail(f"{rel(path)}: {exc}")
    check.counts["files"] = len(files)
    return check


def check_schema_validity() -> Check:
    check = Check("QA-03", "JSON Schemas are themselves valid")
    if Draft202012Validator is None:
        check.fail("jsonschema is not installed")
        return check
    count = 0
    for path in iter_files(".json"):
        data = read_json(path)
        if isinstance(data, dict) and "$schema" in data:
            count += 1
            try:
                Draft202012Validator.check_schema(data)
            except Exception as exc:
                check.fail(f"{rel(path)}: {exc}")
    check.counts["schemas"] = count
    return check


def check_schema_compliance() -> Check:
    check = Check("QA-04", "Instances conform to their schemas")
    if Draft202012Validator is None:
        check.fail("jsonschema is not installed")
        return check

    device_schema = read_json(ROOT / "devices/device-record.schema.json")
    validator = Draft202012Validator(device_schema)
    records = 0
    for path in sorted((ROOT / "devices/catalogue").glob("*.yaml")):
        data = read_yaml(path)
        items = data if isinstance(data, list) else [data]
        for item in items:
            records += 1
            for error in validator.iter_errors(item):
                check.fail(f"{rel(path)}: {item.get('device_id')}: {error.message}")

    topology_schema = read_json(ROOT / "schemas/topology.schema.json")
    topology_validator = Draft202012Validator(topology_schema)
    fixtures = 0
    for path in sorted((ROOT / "tests/fixtures").glob("topology-*.json")):
        fixtures += 1
        for error in topology_validator.iter_errors(read_json(path)):
            check.fail(f"{rel(path)}: {error.message}")

    check.counts["device_records"] = records
    check.counts["topology_fixtures"] = fixtures

    ir_schema = read_json(ROOT / "schemas/generation-ir.schema.json")
    ir_validator = Draft202012Validator(ir_schema)
    ir_fixtures = 0
    for path in sorted((ROOT / "tests/fixtures").glob("ir-minimal-valid.json")):
        ir_fixtures += 1
        for error in ir_validator.iter_errors(read_json(path)):
            check.fail(f"{rel(path)}: {error.message}")

    exporter_schema = read_json(ROOT / "schemas/exporter-result.schema.json")
    exporter_validator = Draft202012Validator(exporter_schema)
    exporter_fixtures = 0
    for path in sorted((ROOT / "tests/fixtures").glob("exporter-result-*.json")):
        exporter_fixtures += 1
        for error in exporter_validator.iter_errors(read_json(path)):
            check.fail(f"{rel(path)}: {error.message}")

    check.counts["ir_fixtures"] = ir_fixtures
    check.counts["exporter_fixtures"] = exporter_fixtures
    return check


def check_unique_ids() -> Check:
    check = Check("QA-05", "Identifiers are unique")
    seen_rules: dict[str, str] = {}
    for path in sorted((ROOT / "validations").rglob("*.md")):
        for rule_id in RULE_HEADING_RE.findall(path.read_text(encoding="utf-8")):
            if rule_id in seen_rules:
                check.fail(f"duplicate validation ID {rule_id}: {seen_rules[rule_id]} and {rel(path)}")
            seen_rules[rule_id] = rel(path)

    seen_skills: dict[str, str] = {}
    for path in sorted((ROOT / "skills").rglob("SKILL.md")):
        data = frontmatter(path)
        name = (data or {}).get("name")
        if not name:
            check.fail(f"{rel(path)}: missing frontmatter name")
            continue
        if name in seen_skills:
            check.fail(f"duplicate skill name {name}: {seen_skills[name]} and {rel(path)}")
        seen_skills[name] = rel(path)

    seen_devices: dict[str, str] = {}
    for path in sorted((ROOT / "devices/catalogue").glob("*.yaml")):
        data = read_yaml(path)
        items = data if isinstance(data, list) else [data]
        for item in items:
            device_id = item.get("device_id")
            if device_id in seen_devices:
                check.fail(f"duplicate device ID {device_id}: {seen_devices[device_id]} and {rel(path)}")
            seen_devices[device_id] = rel(path)

    seen_cases: dict[str, str] = {}
    for path in sorted((ROOT / "tests").glob("*.yaml")):
        data = read_yaml(path)
        for case in (data or {}).get("cases", []) or []:
            case_id = case.get("id")
            if case_id in seen_cases:
                check.fail(f"duplicate test case ID {case_id}: {seen_cases[case_id]} and {rel(path)}")
            seen_cases[case_id] = rel(path)

    check.counts.update(rules=len(seen_rules), skills=len(seen_skills), devices=len(seen_devices), test_cases=len(seen_cases))
    return check


def _extract_refs(text: str):
    for match in BACKTICK_RE.finditer(text):
        raw = match.group(1).strip()
        if not raw.startswith(TOP_LEVEL_DIRS):
            continue
        if "#" in raw:
            raw = raw.split("#", 1)[0]
        if any(token in raw for token in ("...", "*", "<", ">", " ")):
            continue
        raw = raw.rstrip(".,;:)")
        if raw:
            yield raw


def check_references() -> Check:
    check = Check("QA-06", "Referenced paths and source IDs exist")
    refs = 0
    for path in sorted(ROOT.rglob("*.md")):
        for ref in _extract_refs(path.read_text(encoding="utf-8")):
            refs += 1
            if not (ROOT / ref).exists():
                check.fail(f"{rel(path)}: missing path {ref}")

    register = (ROOT / "sources/source-register.md").read_text(encoding="utf-8")
    known_sources = set(re.findall(r"^\|\s*(SRC-[A-Z0-9-]+)\s*\|", register, re.MULTILINE))
    source_refs = 0
    for path in list(iter_files(".md", ".yaml", ".yml")) + list(iter_files(".json")):
        text = path.read_text(encoding="utf-8")
        for source_id in SOURCE_ID_RE.findall(text):
            source_refs += 1
            if source_id not in known_sources:
                check.fail(f"{rel(path)}: unknown source ID {source_id}")
    check.counts.update(path_refs=refs, source_refs=source_refs)
    return check


def check_skill_guide_links() -> Check:
    check = Check("QA-07", "Skill-to-guide and skill-to-validation references resolve")
    links = 0
    for path in sorted((ROOT / "skills").rglob("SKILL.md")):
        for ref in _extract_refs(path.read_text(encoding="utf-8")):
            links += 1
            if not (ROOT / ref).exists():
                check.fail(f"{rel(path)}: broken reference {ref}")
    check.counts["links"] = links
    return check


def check_validation_coverage() -> Check:
    check = Check("QA-08", "Every validation rule has positive and negative cases")
    rules = set()
    for path in sorted((ROOT / "validations").rglob("*.md")):
        rules.update(RULE_HEADING_RE.findall(path.read_text(encoding="utf-8")))

    suite = read_yaml(ROOT / "tests/validation-test-cases.yaml") or {}
    cases = suite.get("cases", []) or []
    coverage: dict[str, set[str]] = {}
    for case in cases:
        rule = case.get("rule")
        expected = case.get("expected")
        if rule not in rules:
            check.fail(f"{case.get('id')}: unknown rule {rule}")
            continue
        coverage.setdefault(rule, set()).add(expected)

    for rule in sorted(rules):
        got = coverage.get(rule, set())
        if "pass" not in got or "fail" not in got:
            check.fail(f"{rule}: missing {'positive' if 'pass' not in got else 'negative'} case")
    check.counts.update(rules=len(rules), cases=len(cases))
    return check


def check_compatibility_consistency() -> Check:
    check = Check("QA-09", "Compatibility matrices are consistent")
    manifest = read_yaml(ROOT / "manifest.yaml")
    matrix = read_yaml(ROOT / "compatibility/version-matrix.yaml")
    file_matrix = read_yaml(ROOT / "compatibility/file-format-matrix.yaml")

    manifest_versions = [item["version"] for item in manifest["knowledge_base"]["target_versions"]]
    matrix_versions = [item["version"] for item in matrix["packet_tracer_versions"]]
    file_versions = [item["version"] for item in file_matrix["versions"]]

    if sorted(manifest_versions) != sorted(matrix_versions):
        check.fail(f"manifest versions {manifest_versions} != version matrix {matrix_versions}")
    if sorted(manifest_versions) != sorted(file_versions):
        check.fail(f"manifest versions {manifest_versions} != file-format matrix {file_versions}")

    for row in matrix["packet_tracer_versions"]:
        version = row["version"]
        if row.get("overall_status") not in STATUS_VOCAB:
            check.fail(f"{version}: invalid overall_status {row.get('overall_status')}")
        for fmt, record in (row.get("outputs") or {}).items():
            if record.get("status") not in STATUS_VOCAB:
                check.fail(f"{version}/{fmt}: invalid status {record.get('status')}")
            if record.get("status") == "verified" and not record.get("evidence"):
                check.fail(f"{version}/{fmt}: verified without evidence")
    check.counts["versions"] = len(matrix_versions)
    return check


def check_commercial_cases() -> Check:
    check = Check("QA-10", "Entitlement and credit test cases are complete")
    ent = read_yaml(ROOT / "tests/entitlement-test-cases.yaml") or {}
    for case in ent.get("cases", []) or []:
        requested = set(case.get("requested_outputs", []))
        owned = set(case.get("account_entitlements", []))
        expected = case.get("expected")
        if "pka" in requested and "pka_generation" not in owned:
            if expected == "allow" or (isinstance(expected, dict) and not expected.get("deny")):
                check.fail(f"{case.get('id')}: unentitled pka request must be denied")
        if case.get("client_claims") and expected == "allow":
            check.fail(f"{case.get('id')}: client claims must not grant access")

    credit = read_yaml(ROOT / "tests/credit-accounting-test-cases.yaml") or {}
    covered: set[str] = set()
    for case in credit.get("cases", []) or []:
        covered.update(case.get("covers", []))
        if "then" not in case or "given" not in case:
            check.fail(f"{case.get('id')}: missing given/then")
    missing = REQUIRED_CREDIT_COVERAGE - covered
    if missing:
        check.fail(f"missing credit coverage: {sorted(missing)}")
    check.counts.update(entitlement_cases=len(ent.get("cases", []) or []), credit_cases=len(credit.get("cases", []) or []))
    return check


# ---------------------------------------------------------------------------
# Reference validators (executed against fixtures)
# ---------------------------------------------------------------------------

def v_top_001(topology: dict) -> list[str]:
    devices = {d["id"]: d for d in topology.get("devices", [])}
    errors = []
    for link in topology.get("links", []):
        for side in ("a", "b"):
            device_id = link.get(f"{side}_device")
            interface = link.get(f"{side}_interface")
            if device_id not in devices:
                errors.append(f"{link.get('id')}: unknown device {device_id}")
            elif interface not in {i["name"] for i in devices[device_id].get("interfaces", [])}:
                errors.append(f"{link.get('id')}: unknown interface {device_id}/{interface}")
    return errors


def v_top_003(topology: dict) -> list[str]:
    errors = []
    for key in ("devices", "links", "segments"):
        seen = set()
        for item in topology.get(key, []):
            item_id = item.get("id")
            if item_id in seen:
                errors.append(f"duplicate {key} ID {item_id}")
            seen.add(item_id)
    for device in topology.get("devices", []):
        seen = set()
        for interface in device.get("interfaces", []):
            name = interface.get("name")
            if name in seen:
                errors.append(f"duplicate interface {device.get('id')}/{name}")
            seen.add(name)
    return errors


def v_top_004(topology: dict) -> list[str]:
    declared = {s.get("vlan_id") for s in topology.get("segments", []) if s.get("vlan_id") is not None}
    errors = []
    for segment in topology.get("segments", []):
        if segment.get("kind") == "vlan" and segment.get("vlan_id") is None:
            errors.append(f"{segment.get('id')}: vlan segment without vlan_id")
        if segment.get("vlan_id") is not None and segment["vlan_id"] not in declared:
            errors.append(f"{segment.get('id')}: undeclared VLAN {segment['vlan_id']}")
    for device in topology.get("devices", []):
        for interface in device.get("interfaces", []):
            vlan = interface.get("vlan_id")
            if vlan is not None and vlan not in declared:
                errors.append(f"{device.get('id')}/{interface.get('name')}: undeclared VLAN {vlan}")
    return errors


def v_ip_003(topology: dict) -> list[str]:
    networks = []
    for segment in topology.get("segments", []):
        prefix = segment.get("ipv4_prefix")
        if prefix:
            networks.append((segment.get("id"), ipaddress.ip_network(prefix, strict=False)))
    errors = []
    for i, (id_a, net_a) in enumerate(networks):
        for id_b, net_b in networks[i + 1:]:
            if net_a.overlaps(net_b):
                errors.append(f"{id_a} {net_a} overlaps {id_b} {net_b}")
    return errors


def v_ip_001(cases: list[dict]) -> list[tuple[str, str, str]]:
    results = []
    for case in cases:
        seen: dict[str, set[str]] = {}
        duplicate = False
        for interface in case.get("interfaces", []):
            address = interface.get("ipv4")
            if address is None:
                continue
            domain = case.get("routing_domain", "default")
            if address in seen.setdefault(domain, set()):
                duplicate = True
            seen[domain].add(address)
        actual = "fail" if duplicate else "pass"
        results.append((case.get("case"), case.get("expected"), actual))
    return results


def v_ir_references(ir: dict) -> list[str]:
    errors: list[str] = []
    device_ids: set[str] = set()
    interface_owner: dict[str, str] = {}
    for device in ir.get("devices", []):
        device_id = device.get("id")
        if device_id in device_ids:
            errors.append(f"duplicate device ID {device_id}")
        device_ids.add(device_id)
        for interface in device.get("interfaces", []):
            interface_id = interface.get("id")
            if interface_id in interface_owner:
                errors.append(f"duplicate interface ID {interface_id}")
            interface_owner[interface_id] = device_id

    link_ids: set[str] = set()
    for link in ir.get("links", []):
        link_id = link.get("id")
        if link_id in link_ids:
            errors.append(f"duplicate link ID {link_id}")
        link_ids.add(link_id)
        for side in ("a", "b"):
            device_id = link.get(f"{side}_device")
            interface_id = link.get(f"{side}_interface")
            if device_id not in device_ids:
                errors.append(f"{link_id}: unknown device {device_id}")
            elif interface_owner.get(interface_id) != device_id:
                errors.append(f"{link_id}: interface {interface_id} does not belong to {device_id}")

    segment_ids = {segment.get("id") for segment in ir.get("segments", [])}
    for device in ir.get("devices", []):
        for interface in device.get("interfaces", []):
            linked = interface.get("connected_link_id")
            if linked is not None and linked not in link_ids:
                errors.append(f"{interface.get('id')}: unknown link {linked}")

    for network in ir.get("addressing", {}).get("ipv4_networks", []):
        if network.get("segment_id") not in segment_ids:
            errors.append(f"addressing references unknown segment {network.get('segment_id')}")

    services = ir.get("services", {})
    for pool in services.get("dhcp_pools", []):
        if pool.get("segment_id") not in segment_ids:
            errors.append(f"{pool.get('pool_id')}: unknown segment {pool.get('segment_id')}")
        if pool.get("server_device_id") not in device_ids:
            errors.append(f"{pool.get('pool_id')}: unknown server {pool.get('server_device_id')}")
    for rule in services.get("nat_rules", []):
        if rule.get("device_id") not in device_ids:
            errors.append(f"{rule.get('rule_id')}: unknown device {rule.get('device_id')}")
        for key in ("inside_interface_id", "outside_interface_id"):
            if rule.get(key) not in interface_owner:
                errors.append(f"{rule.get('rule_id')}: unknown interface {rule.get(key)}")
    for acl in services.get("acls", []):
        if acl.get("device_id") not in device_ids:
            errors.append(f"{acl.get('acl_id')}: unknown device {acl.get('device_id')}")
        if acl.get("application_interface_id") not in interface_owner:
            errors.append(f"{acl.get('acl_id')}: unknown interface {acl.get('application_interface_id')}")
    routing = services.get("routing", {})
    for route in routing.get("static_routes", []):
        if route.get("device_id") not in device_ids:
            errors.append(f"{route.get('route_id')}: unknown device {route.get('device_id')}")
    for process in routing.get("ospf_processes", []):
        if process.get("device_id") not in device_ids:
            errors.append(f"OSPF {process.get('process_id')}: unknown device {process.get('device_id')}")
        for interface_id in process.get("passive_interface_ids", []):
            if interface_id not in interface_owner:
                errors.append(f"OSPF {process.get('process_id')}: unknown passive interface {interface_id}")
    for ssid in services.get("wireless", []):
        if ssid.get("access_point_id") not in device_ids:
            errors.append(f"{ssid.get('ssid_id')}: unknown access point {ssid.get('access_point_id')}")
    return errors


def check_fixtures() -> Check:
    check = Check("QA-11", "Positive and negative fixtures are declared and valid")
    index = read_yaml(ROOT / "tests/fixtures/index.yaml") or {}
    entries = index.get("fixtures", []) or []
    expectations: list[str] = []
    for entry in entries:
        path = ROOT / entry["file"]
        if not path.exists():
            check.fail(f"missing fixture {entry['file']}")
            continue
        try:
            read_json(path)
        except Exception as exc:
            check.fail(f"{entry['file']}: {exc}")
            continue
        expectations.extend(v for v in (entry.get("expected") or {}).values() if v in ("pass", "fail"))
    if "pass" not in expectations:
        check.fail("no positive fixture expectation declared")
    if "fail" not in expectations:
        check.fail("no negative fixture expectation declared")
    check.counts["fixtures"] = len(entries)
    return check


def check_reference_execution() -> Check:
    check = Check("QA-12", "Reference validators execute on fixtures")
    index = read_yaml(ROOT / "tests/fixtures/index.yaml") or {}
    validators = {
        "TOP-001": v_top_001,
        "TOP-003": v_top_003,
        "TOP-004": v_top_004,
        "IP-003": v_ip_003,
    }
    executed = 0
    for entry in index.get("fixtures", []) or []:
        path = ROOT / entry["file"]
        expected_map = entry.get("expected") or {}
        if entry["file"].endswith("ip-001-cases.json"):
            for name, expected, actual in v_ip_001(read_json(path)):
                executed += 1
                if expected != actual:
                    check.fail(f"IP-001/{name}: expected {expected}, got {actual}")
            continue
        topology = read_json(path)
        for rule, expected in expected_map.items():
            if rule not in validators:
                continue
            executed += 1
            errors = validators[rule](topology)
            actual = "fail" if errors else "pass"
            if actual != expected:
                check.fail(f"{entry['file']}/{rule}: expected {expected}, got {actual} ({errors[:2]})")
    for entry in index.get("ir_fixtures", []) or []:
        executed += 1
        errors = v_ir_references(read_json(ROOT / entry["file"]))
        actual = "fail" if errors else "pass"
        expected = entry.get("expected_references")
        if actual != expected:
            check.fail(f"{entry['file']}/IR-references: expected {expected}, got {actual} ({errors[:2]})")
    check.counts["executed_cases"] = executed
    return check


# ---------------------------------------------------------------------------
# Governance checks
# ---------------------------------------------------------------------------

def check_manifest_and_decisions() -> Check:
    check = Check("QA-13", "Manifest layout and unresolved product decisions are honest")
    manifest = read_yaml(ROOT / "manifest.yaml")
    for directory in manifest["knowledge_base"].get("layout", []):
        if not (ROOT / directory).is_dir():
            check.fail(f"missing layout directory {directory}")

    credits = manifest.get("usage_credits", {})
    unresolved = [
        credits.get("free_plan", {}).get("allowance_per_cycle"),
        credits.get("free_plan", {}).get("reset_policy"),
        credits.get("paid_plan", {}).get("allowance_per_cycle"),
        credits.get("paid_plan", {}).get("overage_policy"),
        credits.get("operation_costs", {}).get("pkt_generation"),
        credits.get("operation_costs", {}).get("pka_generation"),
        credits.get("accounting", {}).get("failed_job_refund_policy"),
    ]
    if any(value is not None for value in unresolved):
        check.fail("a product-decision field was given an invented value")

    plan_schema = read_json(ROOT / "schemas/plan-configuration.schema.json")
    defaults = list(find_key(plan_schema, "default"))
    if defaults:
        check.fail("plan configuration schema defines default allowance or cost values")
    check.counts["layout_dirs"] = len(manifest["knowledge_base"].get("layout", []))
    return check


def check_skills() -> Check:
    check = Check("QA-14", "Required skills exist with valid frontmatter")
    for area, directory in REQUIRED_SKILLS.items():
        path = ROOT / directory / "SKILL.md"
        if not path.exists():
            check.fail(f"missing skill {area} ({directory})")
            continue
        data = frontmatter(path) or {}
        if not data.get("name") or not data.get("description"):
            check.fail(f"{rel(path)}: missing name or description frontmatter")
    check.counts["required_skills"] = len(REQUIRED_SKILLS)
    return check


def check_validation_specs() -> Check:
    check = Check("QA-15", "Validation specifications have required structure")
    count = 0
    for path in sorted((ROOT / "validations").rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        if not RULE_HEADING_RE.search(text):
            continue
        count += 1
        if "- Severity:" not in text:
            check.fail(f"{rel(path)}: missing severity")
        if not any(token in text for token in ("- Algorithm:", "- Detect:", "- Rule:")):
            check.fail(f"{rel(path)}: missing algorithm/detection description")
        tests = re.search(r"^## Tests\s*$(.*)", text, re.MULTILINE | re.DOTALL)
        if not tests:
            check.fail(f"{rel(path)}: missing '## Tests' section")
            continue
        items = re.findall(r"^\s*(?:\d+\.|[-*])\s+\S", tests.group(1), re.MULTILINE)
        if len(items) < 2:
            check.fail(f"{rel(path)}: fewer than two test items")
    check.counts["rule_files"] = count
    return check


def check_evidence_honesty() -> Check:
    check = Check("QA-16", "No verified status without evidence")
    for path in sorted((ROOT / "devices/catalogue").glob("*.yaml")):
        data = read_yaml(path)
        items = data if isinstance(data, list) else [data]
        for item in items:
            if item.get("compatibility_status") == "verified" and not item.get("test_ids"):
                check.fail(f"{rel(path)}: {item.get('device_id')} verified without test IDs")
    matrix = read_yaml(ROOT / "compatibility/version-matrix.yaml")
    for row in matrix["packet_tracer_versions"]:
        if row.get("overall_status") == "verified" and not row.get("evidence"):
            check.fail(f"{row['version']}: verified without evidence")
    check.counts["device_records"] = sum(
        1 for path in sorted((ROOT / "devices/catalogue").glob("*.yaml"))
        for _ in ((read_yaml(path) if isinstance(read_yaml(path), list) else [read_yaml(path)]))
    )
    return check


def _walk_json(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk_json(value)
    elif isinstance(node, list):
        for item in node:
            yield from _walk_json(item)


def check_semantic_consistency() -> Check:
    check = Check("QA-17", "Cross-file semantic consistency")
    manifest = read_yaml(ROOT / "manifest.yaml")
    version = manifest["knowledge_base"]["version"]

    readme = re.search(r"Version `([0-9]+\.[0-9]+\.[0-9]+)`", (ROOT / "README.md").read_text(encoding="utf-8"))
    if not readme or readme.group(1) != version:
        check.fail(f"README version does not match manifest {version}")
    changelog = re.search(r"^##\s+([0-9]+\.[0-9]+\.[0-9]+)", (ROOT / "changelog.md").read_text(encoding="utf-8"), re.MULTILINE)
    if not changelog or changelog.group(1) != version:
        check.fail(f"changelog latest version does not match manifest {version}")

    features = set((read_yaml(ROOT / "schemas/feature-entitlements.yaml") or {}).get("features", {}))
    manifest_features = set(manifest.get("commercial_features", {}))
    if features != manifest_features:
        check.fail(f"manifest features {sorted(manifest_features)} != entitlement schema {sorted(features)}")

    plan = read_json(ROOT / "schemas/plan-configuration.schema.json")
    plan_features = set(plan["properties"]["plans"]["items"]["properties"]["entitlements"]["items"]["enum"])
    if not plan_features <= features:
        check.fail(f"plan schema has unknown entitlements {sorted(plan_features - features)}")
    if list(find_key(plan, "default")):
        check.fail("plan configuration schema defines a default value")

    request = read_json(ROOT / "schemas/network-request.schema.json")
    outputs = set(request["properties"]["requested_output"]["enum"]) - {"both"}
    if outputs != {"pkt", "pka"}:
        check.fail(f"network-request outputs {sorted(outputs)} do not match pkt/pka")

    for path in iter_files(".json"):
        data = read_json(path)
        if not (isinstance(data, dict) and "$schema" in data):
            continue
        for node in _walk_json(data):
            required = node.get("required")
            if required and "properties" in node:
                missing = [name for name in required if name not in node["properties"]]
                if missing:
                    check.fail(f"{rel(path)}: required fields not defined: {missing}")

    catalogue_ids = set()
    for path in sorted((ROOT / "devices/catalogue").glob("*.yaml")):
        data = read_yaml(path)
        for item in (data if isinstance(data, list) else [data]):
            catalogue_ids.add(item.get("device_id"))
    for path in sorted((ROOT / "tests/fixtures").glob("topology-*.json")):
        for device in read_json(path).get("devices", []):
            if device.get("device_id") not in catalogue_ids:
                check.fail(f"{rel(path)}: device_id {device.get('device_id')} not in catalogue")

    for key, value in (manifest["knowledge_base"].get("governance") or {}).items():
        if not (ROOT / value).exists():
            check.fail(f"governance path missing for {key}: {value}")

    yaml_files = 0
    for path in iter_files(".yaml", ".yml"):
        yaml_files += 1
        try:
            yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
        except Exception as exc:
            check.fail(f"{rel(path)}: {exc}")

    rule_ids = set()
    for path in sorted((ROOT / "validations").rglob("*.md")):
        rule_ids.update(RULE_HEADING_RE.findall(path.read_text(encoding="utf-8")))
    prefixes = {rule.split("-")[0] for rule in rule_ids}
    rule_refs = 0
    for path in sorted((ROOT / "skills").rglob("*.md")) + sorted((ROOT / "guides").rglob("*.md")):
        for token in re.findall(r"\b([A-Z]{2,4}-\d{3})\b", path.read_text(encoding="utf-8")):
            if token.split("-")[0] in prefixes:
                rule_refs += 1
                if token not in rule_ids:
                    check.fail(f"{rel(path)}: unknown validation rule {token}")

    register = (ROOT / "sources/source-register.md").read_text(encoding="utf-8")
    main_register = register.split("## Retrieval log")[0]
    source_ids = re.findall(r"^\|\s*(SRC-[A-Z0-9-]+)\s*\|", main_register, re.MULTILINE)
    if len(source_ids) != len(set(source_ids)):
        check.fail("duplicate source IDs in the source register")

    check.counts.update(yaml_files=yaml_files, rule_refs=rule_refs, source_ids=len(source_ids))
    return check


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def run_checks() -> list[Check]:
    return [
        check_json_validity(),
        check_yaml_validity(),
        check_schema_validity(),
        check_schema_compliance(),
        check_unique_ids(),
        check_references(),
        check_skill_guide_links(),
        check_validation_coverage(),
        check_compatibility_consistency(),
        check_commercial_cases(),
        check_fixtures(),
        check_reference_execution(),
        check_manifest_and_decisions(),
        check_skills(),
        check_validation_specs(),
        check_evidence_honesty(),
        check_semantic_consistency(),
    ]


def render_report(checks: list[Check]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    passed = sum(1 for c in checks if c.status == "PASS")
    failed = len(checks) - passed
    lines = [
        "# Automated test report",
        "",
        f"- Generated: {now}",
        f"- Runner: `tests/qa/run_kb_checks.py`",
        f"- Environment: Python {sys.version.split()[0]} on {platform.system()} {platform.release()}",
        f"- Result: **{passed} passed, {failed} failed**",
        "",
        "These checks validate knowledge-base structure and a small set of reference validators.",
        "No Packet Tracer acceptance test was executed. No `.pkt` or `.pka` file was opened.",
        "",
        "| Check | Description | Result | Counts |",
        "|---|---|---|---|",
    ]
    for check in checks:
        counts = ", ".join(f"{k}={v}" for k, v in check.counts.items())
        lines.append(f"| {check.check_id} | {check.name} | {check.status} | {counts} |")
    failures = [check for check in checks if check.status == "FAIL"]
    if failures:
        lines += ["", "## Failures", ""]
        for check in failures:
            for detail in check.details:
                lines.append(f"- {check.check_id}: {detail}")
    else:
        lines += ["", "## Failures", "", "None."]
    lines += [
        "",
        "## Specified but not executed",
        "",
        "- Packet Tracer acceptance tests for 8.2.2, 9.0.0, and 9.0.1.",
        "- `.pkt` and `.pka` open/save/assessment tests.",
        "- Device interface and CLI feature tests.",
        "- Commercial accounting runtime tests: the cases in `tests/credit-accounting-test-cases.yaml` are specifications, not an implemented billing engine.",
        "- Validation rules without a reference implementation in the QA runner: see `tests/fixtures/index.yaml` for the executed subset.",
        "",
        "A declared test case is not a passing test. Never report unexecuted tests as passing.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run knowledge-base QA checks")
    parser.add_argument("--write-report", metavar="PATH", help="write a Markdown report")
    parser.add_argument("--verbose", action="store_true", help="print failure details")
    args = parser.parse_args()

    checks = run_checks()
    failed = 0
    for check in checks:
        counts = ", ".join(f"{k}={v}" for k, v in check.counts.items())
        print(f"{check.check_id} {check.status:4} {check.name}" + (f" ({counts})" if counts else ""))
        if check.status == "FAIL":
            failed += 1
            if args.verbose:
                for detail in check.details:
                    print(f"       - {detail}")
    print(f"\n{len(checks) - failed} passed, {failed} failed")

    if args.write_report:
        report_path = ROOT / args.write_report
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(render_report(checks), encoding="utf-8")
        print(f"report written to {args.write_report}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
