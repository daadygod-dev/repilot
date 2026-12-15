# Observability specification

- Date: 2026-12-15
- Status: specification plus an in-memory reference implementation (`ptgen.observability`); no log sink, metrics backend, or tracing exporter is implemented
- Schema: `app-core/schemas/observation-event.schema.json`

## 1. Goals

- Make every generation job explainable after the fact.
- Correlate a user request, its IR, validation, configuration plan, and export attempt.
- Preserve reproducibility metadata without logging secrets.
- Stay backend-agnostic: the same events can feed a file, a log service, or OpenTelemetry later.

## 2. Identifiers

| Field | Meaning | Source |
|---|---|---|
| `job_id` | Generation job identifier | Caller-supplied, stable across retries |
| `correlation_id` | Ties together all events for one user action | Caller or generated once per pipeline |
| `event_id` | Unique event identifier | Generated per event |
| `generation_id` | IR generation identifier | Pipeline input |
| `ir_sha256` | Canonical hash of the IR | `ptgen.canonical.sha256_json` |

Job and correlation IDs are opaque strings. They must never contain personal data.

## 3. Event model

Fields:

- `event_id` (string, required)
- `job_id` (string, required)
- `correlation_id` (string, required)
- `stage` (enum, required): `requirements`, `ir_compile`, `ir_validation`, `topology`, `network_planning`, `configuration`, `validation`, `export`
- `status` (enum, required): `started`, `completed`, `failed`, `blocked`
- `timestamp` (RFC 3339 UTC, required)
- `duration_ms` (number or null)
- `details` (object): stage-specific metadata

Example:

```json
{
  "event_id": "EVT-...",
  "job_id": "JOB-...",
  "correlation_id": "CORR-...",
  "stage": "validation",
  "status": "completed",
  "timestamp": "2026-12-15T12:00:00.000Z",
  "duration_ms": 12.5,
  "details": {"overall_status": "pass_with_warnings", "findings": 18}
}
```

## 4. Stage details

| Stage | Useful details |
|---|---|
| requirements | device counts, contradictions, open questions count |
| ir_compile | design override used, generation ID, KB version |
| ir_validation | schema/semantic finding counts, IR hash |
| topology | device/link/segment counts, assignment errors |
| network_planning | VLAN/subnet/route/pool counts |
| configuration | sections, emitted lines, blocked intents, template versions |
| validation | overall status, rule failures, skipped rules |
| export | exporter status/code, artifact hash (future) |

## 5. Redaction rules

Never log:

- passwords, enable secrets, SNMP community strings, API keys, bearer tokens;
- full payment data or government identifiers;
- raw request text by default (it may contain secrets or personal data);
- Packet Tracer activity passwords (the API exposes only an MD5 hash, which is still sensitive).

The reference implementation redacts secret-named object keys and `key=value`/`key: value` patterns. Redaction is defense in depth, not permission to pass secrets.

## 6. Retention and access

- Operational events: short retention, access limited to engineering.
- Audit events (entitlement decisions, credit reservations, export attempts): longer retention, immutable storage, access limited to audit and security.
- Artifacts: retained with their IR hash, validation report, entitlement decision, and reservation reference.
- Retention durations are product decisions and are not set here.

## 7. Metrics (future)

Suggested counters/histograms, mapping directly to pipeline stages:

- `generation_jobs_total{status}`
- `generation_stage_duration_ms{stage}`
- `validation_findings_total{rule_id,severity}`
- `configuration_blocked_intents_total{capability}`
- `export_attempts_total{status,code}`
- `ir_bytes`, `device_count`, `link_count`
- `credit_reservations_total{status}`
- `entitlement_denials_total{feature}`

No metric backend is added in this phase.

## 8. Tracing (future)

Each job is a trace; each stage is a span. Attributes mirror the event fields. The IR hash and KB version make a run reproducible. OpenTelemetry is a possible later mapping and is not a dependency now.

## 9. Reproducibility metadata

Record for every job:

- IR hash (`sha256_json` of canonical IR)
- IR version and generator version
- Knowledge-base version (from `manifest.yaml`)
- Packet Tracer target version
- Configuration template versions (`ptgen.versions.TEMPLATE_VERSIONS`)
- Exporter version and artifact hash (when an authorized exporter exists)
- Test IDs for any acceptance test

## 10. Current implementation status

Implemented and tested:

- `ObservationEvent`, `EventRecorder`, stage/status enums, redaction, and schema validation.
- Pipeline emits one event per stage.

Not implemented:

- durable sink, log rotation, metrics, tracing, sampling, alerting, retention jobs.
