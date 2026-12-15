# ptgen app-core

Offline engineering core for the Cisco Packet Tracer network generator.

This is a separate application from the knowledge base in `../knowledge-base`. It implements the provider-independent pipeline:

```
natural-language requirements
  -> structured requirements
  -> Intermediate Representation (IR)
  -> topology model
  -> network engineering plans
  -> configuration plan
  -> validation report
  -> exporter boundary (unavailable)
```

## Status

- Version: 0.1.0
- Packet Tracer file generation: **not implemented**. The exporter boundary returns `not_authorized` / `unsupported`.
- No Packet Tracer acceptance test has been executed.
- Device interfaces are never invented: they must come from the IR, which in turn must come from an evidenced device record.

## Requirements

- Python 3.11+ (developed on Python 3.15)
- `jsonschema` (IR schema validation)
- `PyYAML` (reading the knowledge-base catalogue and capability records)

No other runtime dependencies.

## Layout

```
app-core/
  src/ptgen/
    ir/            IR loading, schema, version, semantics
    topology/      device/link/interface model and engine
    networking/    IPv4, VLSM, addressing, VLAN, routing, OSPF, DHCP, NAT, ACL
    config/        capability-aware configuration planning
    validation/    24-rule validation engine
    exporter/      exporter boundary (unavailable)
    requirements/  deterministic NL subset -> requirements -> IR
    pipeline.py    safe-failure orchestration and stage events
    limits.py      resource limits
    security.py    path containment, redaction, YAML safety
    versions.py    Packet Tracer / knowledge-base / template versions
    observability.py  structured events
  schemas/         observation event schema
  benchmarks/      performance benchmark and raw results
  tests/           unit, integration, schema, security, reliability, scenarios
  docs/            assessments, specifications, developer guide, reports
  run_tests.py     reproducible test entry point
```

## Run

```powershell
python run_tests.py
```

Or:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

## Knowledge-base dependency

The core reads device catalogue, capability records, and the version matrix from `../knowledge-base` (override with `PT_KB_PATH`). It does not modify the knowledge base.

## What this is not

- No frontend.
- No billing runtime.
- No `.pkt`/`.pka` writer.
- No reverse-engineered format codec.
- No claim that any Packet Tracer device capability is verified.
