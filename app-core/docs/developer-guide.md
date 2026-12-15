# Developer guide

## Overview

`ptgen` is the offline engineering core. It does not export Packet Tracer files. The pipeline is:

```
requirements text -> Requirements -> IR -> Topology -> plans -> configuration plan -> validation report -> exporter boundary
```

## Setup

```powershell
cd app-core
python -m pip install -r requirements.txt
```

Tested with Python 3.15.0, `jsonschema` 4.26.0, `PyYAML` 6.0.3.

## Run tests

```powershell
python run_tests.py
```

Expected: `Ran 278 tests ... OK`.

## Package layout

| Module | Responsibility |
|---|---|
| `ptgen.errors` | `Finding`, `Severity`, exception hierarchy |
| `ptgen.paths` | Knowledge-base and schema locations |
| `ptgen.catalogue` | Read-only device catalogue gateway |
| `ptgen.ir.loader` | JSON parse, version, schema, semantic checks |
| `ptgen.ir.schema` | JSON Schema validation |
| `ptgen.ir.semantic` | Invariants, missing requirements, assumptions |
| `ptgen.ir.version` | IR version compatibility |
| `ptgen.topology.model` | Device, interface, link, segment dataclasses |
| `ptgen.topology.engine` | Relationships, assignment checks, Layer 2 cycles |
| `ptgen.networking.ipv4` | Prefix/address arithmetic |
| `ptgen.networking.vlsm` | Deterministic VLSM allocation |
| `ptgen.networking.addressing` | Gateway/static/DHCP allocation, duplicates, overlap |
| `ptgen.networking.vlan` | VLAN plan and trunk validation |
| `ptgen.networking.routing` | Static routes, next hops, loops |
| `ptgen.networking.ospf` | Router IDs, areas, network statements |
| `ptgen.networking.dhcp` | Pool planning and validation |
| `ptgen.networking.nat` | NAT roles and rules |
| `ptgen.networking.acl` | ACL parsing, shadowing, flow evaluation |
| `ptgen.config.capabilities` | Evidence lookup from the knowledge base |
| `ptgen.config.templates` | Device-specific intents |
| `ptgen.config.generator` | Gated configuration plan |
| `ptgen.config.completeness` | Object accounting |
| `ptgen.validation.rules` | The 24 validation rules |
| `ptgen.validation.engine` | Rule dispatch and report |
| `ptgen.exporter.base` | Export boundary that refuses to write |
| `ptgen.requirements.compiler` | Deterministic NL subset -> requirements -> IR |
| `ptgen.pipeline` | Safe-failure orchestration with per-stage events |
| `ptgen.limits` | Resource limits for untrusted input |
| `ptgen.canonical` | Canonical JSON and SHA-256 for reproducibility |
| `ptgen.security` | Path containment, secret redaction, safe YAML, line/hostname guards |
| `ptgen.versions` | Packet Tracer, knowledge-base, and template versions |
| `ptgen.observability` | Structured, redacted observation events |

## Load and validate an IR

```python
from ptgen.ir.loader import IrLoader

result = IrLoader().load_file("path/to/ir.json")
if not result.ok:
    for finding in result.errors:
        print(finding)
ir = result.require()
```

## Generate a configuration plan

```python
from ptgen.config.generator import ConfigurationGenerator
from ptgen.config.capabilities import KnowledgeBaseCapabilities

plan = ConfigurationGenerator(KnowledgeBaseCapabilities()).generate(ir)
print(plan.to_dict())
```

With the current knowledge base, most capabilities are `unknown`, so intents are blocked. That is expected. `documented` capabilities produce lines plus a disclosure.

## Run validation

```python
from ptgen.validation.context import ValidationContext
from ptgen.validation.engine import validate

report = validate(ValidationContext.from_ir(ir))
print(report.overall_status)
print(report.to_dict())
```

Provide optional evidence to enable rules that would otherwise skip:

```python
context = ValidationContext.from_ir(
    ir,
    catalogue=catalogue,
    entitlements={"pkt_generation"},
    trunk_policies=policies,
    interface_capacities={"D1-Fa0": 1},
    interface_areas={"D1-Fa0": "0"},
    configuration_plan=plan,
    target_versions={"9.0.1"},
)
```

## Add a validation rule

1. Write the rule specification in `knowledge-base/validations/<area>/<ID>-<name>.md`.
2. Add positive and negative cases to `knowledge-base/tests/validation-test-cases.yaml`.
3. Implement the function in `ptgen/validation/rules.py` and register it in `RULES`.
4. Add a positive/negative test in `tests/test_validation_rules.py`.
5. If evidence is optional, return a `SKIP` finding when it is absent.
6. Run `python run_tests.py` and the knowledge-base QA.

## Add a capability mapping

1. Add an evidence record to the knowledge base.
2. Map the feature key to its capability ID in `FEATURE_MAP` (`ptgen/config/capabilities.py`).
3. Add a test proving `unknown` blocks and `documented` discloses.

## Add a device template

1. Add an intent in `ptgen/config/templates.py` with a capability key.
2. Reference IR objects only (never free text).
3. Add the source object so completeness can account for it.
4. Test `documented`, `unknown`, and `unsupported` paths.

## Exporter

```python
from ptgen.exporter.base import ExportRequest, PacketTracerExporter

result = PacketTracerExporter().export(ExportRequest(ir, "pkt", "idem-1"))
assert not result.succeeded
```

Do not implement a file writer in this project without Cisco authorization and an acceptance-tested backend.

## Run the full pipeline safely

```python
from ptgen.pipeline import run_generation_pipeline

result = run_generation_pipeline(
    "1 PC, 1 switch, VLAN 10, output pkt, Packet Tracer 9.0.1",
    generation_id="GEN-1",
    entitlements={"pkt_generation"},
    target_versions={"9.0.1"},
)
print(result.status)            # blocked while the exporter is unavailable
print(result.ready_for_export)  # always False in this phase
print(result.to_dict())        # summaries, IR hash, events, errors
```

The pipeline never raises for bad input and never reports success when a required stage failed.

## Security and resource limits

- All IR input goes through `ptgen.limits.Limits` (bytes, devices, interfaces, links, segments, services).
- Requests are limited by character count and device count.
- YAML is loaded only with the safe loader.
- Generated lines are rejected if they contain newlines or control characters; hostnames must be valid IOS hostnames.
- Secrets are redacted from events and from unrecognized request text stored in IR open questions.
- `ensure_within_root` must be used for any future artifact path.
- See `docs/security-assessment.md`.

## Benchmark

```powershell
python benchmarks/run_benchmarks.py --json benchmarks/results.json --markdown benchmarks/results.md
```

Results and analysis: `docs/performance-benchmark.md`.

## Conventions

- Type hints everywhere, `from __future__ import annotations`.
- Dataclasses for value objects.
- Findings, not exceptions, for expected validation failures.
- No network access in tests.
- No device capability without knowledge-base evidence.

## Troubleshooting

- `IR_SCHEMA_MISSING`: the knowledge base is not at `../knowledge-base`; set `PT_KB_PATH`.
- `CONFIG_CAPABILITY_UNVERIFIED`: expected with the current catalogue; capture device evidence first.
- Rule returns `skip`: provide the optional evidence the rule documents.
