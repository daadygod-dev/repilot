# Security assessment - ptgen app-core

- Date: 2026-12-15
- Version: app-core 0.1.0
- Scope: offline engineering core (`app-core/src/ptgen`)
- Method: manual source review, static hygiene scan, adversarial unit tests, dependency inventory
- Not in scope: Packet Tracer itself, the knowledge-base content, a deployed service, authentication, billing

## 1. Threat model

| Input | Trust | Notes |
|---|---|---|
| Natural-language request | Untrusted | Length-limited; parsed by a deterministic subset parser |
| IR JSON | Untrusted | Schema-validated, size/object-limited, semantically checked |
| Configuration strings (ACL rules, interface names, hostnames) | Untrusted | Validated or blocked before emission |
| Knowledge-base YAML | Trusted local content | Still loaded with the safe YAML loader |
| Future artifact paths | Untrusted | Containment helper is provided for future file operations |
| Client-supplied plan/entitlement/balance | Untrusted | Not accepted by the core; commercial specs require server-side resolution |

## 2. Severity definitions

- **High:** could execute code, escape the workspace, or inject configuration.
- **Medium:** denial of service, information disclosure, or unreliable authorization.
- **Low:** hardening or defense in depth.

## 3. Findings

| ID | Severity | Area | Finding | Status | Evidence |
|---|---|---|---|---|---|
| SEC-001 | Medium | Malformed JSON | Invalid JSON, non-object IR, and excessive nesting could crash the loader | **Mitigated** | `IrLoader.loads` returns `IR_JSON_INVALID`, `IR_OBJECT_INVALID`, `IR_JSON_TOO_DEEP`; `tests/test_ir.py`, `tests/test_reliability.py` |
| SEC-002 | High | YAML parsing | Unsafe YAML could construct Python objects | **Mitigated** | Only `yaml.safe_load` is used; `ptgen.security.safe_yaml_load`; static test rejects `yaml.load`, `unsafe_load`, `full_load`; malicious `!!python/object/apply` is rejected in `tests/test_security.py` |
| SEC-003 | Medium | Resource exhaustion | Huge IR or service counts could exhaust memory/CPU | **Mitigated** | `ptgen.limits.Limits` enforced for bytes, devices, interfaces, links, segments, services; tests in `tests/test_reliability.py` |
| SEC-004 | Medium | Oversized request text | Very large descriptions could exhaust memory | **Mitigated** | `max_request_chars` and `max_requested_devices`; `REQ_TEXT_TOO_LARGE`, `REQ_TOO_MANY_DEVICES` |
| SEC-005 | **High** | Configuration injection | Newlines or control characters in IR strings could inject extra CLI lines | **Mitigated** | `unsafe_line_reason`, `valid_hostname` in `ptgen.security`; generator blocks with `CONFIG_LINE_UNSAFE` / `CONFIG_HOSTNAME_INVALID`; `tests/test_config.py` |
| SEC-006 | Medium | Path traversal | Future file operations could escape an artifact root | **Mitigated (helper only)** | `ensure_within_root` resolves `..`, absolute paths, and symlinks; `PATH_OUTSIDE_ROOT`; `tests/test_security.py`. No file-writing code exists yet |
| SEC-007 | High | Unsafe template rendering | A template engine or `eval` could execute untrusted input | **Mitigated** | Plain f-strings; static test rejects `eval(`, `exec(`, `subprocess`, `os.system`, `shell=True`, `pickle.load`; `tests/test_security.py` |
| SEC-008 | Medium | Dependency vulnerabilities | `jsonschema` 4.26.0 and `PyYAML` 6.0.3 are used; no offline CVE database was available | **Open (verification gap)** | Versions recorded. Recommend `pip-audit`/Dependabot in CI and hash-pinned installs. No vulnerability is claimed or ruled out |
| SEC-009 | Medium | Sensitive information | User text could contain secrets and end up in IR or events | **Mitigated** | `redact_secrets` for patterns and secret-named fields; unrecognized user sentences are redacted before storing in open questions; `tests/test_observability.py`, `tests/test_pipeline.py`. Residual: the raw request string stays in memory only |
| SEC-010 | Medium | Concurrent job isolation | Two jobs could share mutable state or a Packet Tracer instance | **Open** | The core is stateless apart from read-only KB access and per-call objects, but no job isolation, queue, or PT worker model exists. See `production-architecture-review.md` |
| SEC-011 | High | Unauthorized file writing | A codec could be used to bypass licensing | **Mitigated** | `PacketTracerExporter` never writes; returns `not_authorized`/`unsupported`/`not_implemented`; `tests/test_exporter.py`, `tests/test_integration.py` |
| SEC-012 | High | Authorization / multi-tenancy | No authentication or tenant separation exists | **Open (out of scope this phase)** | Required before any multi-user deployment. See `production-architecture-review.md` |

## 4. Summary

- High-severity findings mitigated in the core: SEC-002, SEC-005, SEC-007, SEC-011.
- Open before production: SEC-008 (dependency audit), SEC-010 (job isolation), SEC-012 (authorization/multi-tenancy).
- The core does not accept user YAML. If it ever does, alias-bomb resistance and strict size limits must be added.
- No secrets, passwords, or API keys are logged by the core. Redaction is tested.

## 5. Recommendations

1. Run `pip-audit` (or an equivalent) in CI and pin hashed dependencies.
2. Require authentication, per-tenant authorization, and server-side entitlement resolution before any API exposure.
3. Isolate each generation job in its own process/workspace; never share a Packet Tracer instance between tenants.
4. Keep the exporter behind the legal gate; never add a reverse-engineered codec.
5. Add a log-retention policy and confirm that raw request text is never persisted.

A passing offline test suite does not mean the product is secure in a deployed, multi-user environment.
