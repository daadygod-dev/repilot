# Generation architecture

- Date: 2026-12-15
- Status: specification; no application was implemented
- Goal: convert user requirements into a validated Packet Tracer project through a provider-independent pipeline

## 1. Principles

1. **LLM at the edges, deterministic in the middle.** A model interprets requirements and proposes designs. Schemas, the device catalogue, validators, and Packet Tracer acceptance tests decide what is accepted.
2. **One intermediate representation.** Every downstream stage consumes the IR, never free-form prose.
3. **Provider independence.** No prompt, vendor SDK, or model-specific field appears in the IR or in any downstream contract.
4. **Fail closed.** Unknown compatibility, unknown device capability, or a blocking validation stops export.
5. **Server-side authority.** Entitlements, credits, and the target version are resolved by trusted backend records.
6. **Packet Tracer is the final authority.** A file that passes schema checks is not a valid Packet Tracer artifact until it opens and behaves correctly in the exact release.

## 2. Pipeline

```
User request
  -> requirements analysis        (skill, network-request schema)
  -> network design               (topology candidate + segments)
  -> IR compilation               (generation-ir schema, canonical JSON)
  -> device/interface selection   (device catalogue, exact version)
  -> IP addressing                (addressing plan, validators)
  -> configuration generation     (per-device config models)
  -> static validation            (validation rules, validation-report schema)
  -> compatibility gate           (version matrix, device evidence)
  -> entitlement + credit gate    (server-side decision, atomic reservation)
  -> Packet Tracer export         (Exporter adapter over official IPC)
  -> acceptance testing           (.pkt/.pka opens and behaves in exact version)
  -> artifact + validation report + disclosures
```

Any stage may return a typed failure. Later stages never repair an earlier stage silently.

## 3. Components

| Component | Responsibility | Trust |
|---|---|---|
| Request intake | Authenticate, normalize, assign request ID | Trusted boundary |
| Requirements analyzer | Interpret user intent into structured requirements | Untrusted reasoning; schema-checked |
| Design proposer | Propose topology, VLANs, routing, services | Untrusted reasoning; validated |
| IR compiler | Build the canonical IR from approved objects | Deterministic |
| Catalogue service | Exact-version device/interface records | Trusted data with evidence status |
| Addressing engine | Allocate and check IPv4/IPv6 plans | Deterministic |
| Configuration generator | Emit per-device configuration from IR | Deterministic |
| Validator engine | Run rule set and produce findings | Deterministic |
| Compatibility gate | Enforce exact-version evidence rules | Deterministic |
| Commercial gate | Entitlement and credit decision | Trusted server records |
| Exporter adapter | Drive Packet Tracer via official IPC | Privileged, version-pinned |
| Acceptance harness | Open artifact and execute checks in Packet Tracer | Final authority |
| Artifact store | Immutable outputs with hashes and manifests | Audited |
| Audit log | Decisions, reservations, exports, disclosures | Append-only |

## 4. LLM boundary

The model may:

- extract and classify requirements;
- propose designs and configurations;
- explain trade-offs;
- ask clarifying questions.

The model may not:

- assert device or CLI support;
- self-certify a network;
- invent an interface name, model, version, or file capability;
- approve its own output for export;
- set prices or credit values.

Every model output is parsed against a schema and then validated. A model failure is a normal error path, not a crash.

## 5. IR as the central contract

- Produced by the IR compiler, approved by validation.
- Consumed by the configuration generator, compatibility gate, exporter, and acceptance harness.
- Immutable after export; revisions create a new IR version and generation ID.
- Serialized as canonical JSON with a stable key order and explicit nulls.
- Carries provenance: request ID, assumptions, open questions, catalogue references, source version.

Specification: `docs/intermediate-representation-spec.md`.
Schema: `schemas/generation-ir.schema.json`.

## 6. Exporter interface

The exporter is an adapter, not a formatter that invents a file format.

```
interface Exporter:
    id() -> string
    output_format() -> "pkt" | "pka"
    required_packet_tracer_versions() -> list[VersionRange]
    preflight(ir) -> PreflightResult        # capability, version, entitlement, validation
    export(ir, idempotency_key) -> ExporterResult
    open_and_verify(artifact, version) -> AcceptanceResult
```

Contract rules:

- `export` refuses an IR with a blocking finding, an unknown compatibility status, a missing target version, or a missing entitlement.
- One call produces at most one artifact per requested format.
- The result includes format, byte size, SHA-256, Packet Tracer version, disclosures, and acceptance-test IDs.
- Retries with the same idempotency key return the same result; a conflicting payload is rejected.
- No partial success: if both `.pkt` and `.pka` are requested and one fails, the API reports the failure unless the user explicitly accepted partial output.
- The adapter never writes a reverse-engineered container.

`pkt` and `pka` adapters are separate because the underlying objects differ (`NetworkFile` vs `ActivityFile`).

## 7. Error model

| Code | Stage | Retryable |
|---|---|---|
| `REQUIREMENTS_INCOMPLETE` | Requirements | After user input |
| `SCHEMA_INVALID` | Any contract | No, until fixed |
| `VALIDATION_BLOCKED` | Static validation | After remediation |
| `COMPATIBILITY_UNKNOWN` | Compatibility gate | After evidence is added |
| `TARGET_VERSION_UNSET` | Gate | After selection |
| `PLAN_UPGRADE_REQUIRED` | Commercial gate | After upgrade |
| `INSUFFICIENT_GENERATION_CREDITS` | Commercial gate | After reset/upgrade |
| `GENERATION_CREDIT_RESERVATION_FAILED` | Commercial gate | Yes, with backoff |
| `IDEMPOTENCY_KEY_REUSE` | Any idempotent call | No |
| `EXPORT_BACKEND_UNAVAILABLE` | Export | Yes, bounded |
| `EXPORT_FAILED` | Export | Depends on cause |
| `ACCEPTANCE_TEST_FAILED` | Acceptance | No release |

Errors carry a stable code, a human message, a correlation ID, and never contain secrets.

## 8. Compatibility checks

Before export:

1. The target version is exact and present in `compatibility/version-matrix.yaml`.
2. Every device has a catalogue record with `verified` or disclosed `documented` status.
3. Every interface exists in the exact-version record.
4. Every configured feature has compatible evidence for the device and version.
5. The output format's separate status is checked (`.pkt` and `.pka` differ).
6. `unknown`, `unsupported`, and `not_tested` block automatic generation.

## 9. Deployment modes

| Mode | Description | Status |
|---|---|---|
| A. In-app extension | ExApp/Script Module runs inside the user's Packet Tracer; generates and saves locally | Technically plausible; legal gate |
| B. Backend worker | Server runs Packet Tracer instances and streams artifacts | Technically plausible; higher legal/ops risk |
| C. Text-only assist | Generates validated plans and configuration text for manual use | Fallback; does not produce `.pkt`/`.pka` |

Mode A is the preferred technical path pending legal authorization. See `docs/file-generation-feasibility.md`.

## 10. Security and integrity

- No browser-supplied entitlement, balance, version, or file content is trusted.
- Artifacts are hashed (SHA-256) and stored immutably with their IR, validation report, compatibility report, entitlement decision, and reservation.
- Export jobs are idempotent and audited.
- Secrets are referenced, never embedded in IR, logs, or reports.
- The IPC surface is privileged: an ExApp declares its own security privileges, so only first-party reviewed apps should be distributed.

## 11. Observability

Every generation records:

- request and generation IDs;
- IR hash;
- validation report and rule versions;
- compatibility report with exact version;
- entitlement decision and reservation IDs;
- exporter version and artifact hash;
- acceptance-test results.

## 12. Non-goals

- Frontend implementation.
- Billing runtime.
- File-format reverse engineering.
- Live network automation.
