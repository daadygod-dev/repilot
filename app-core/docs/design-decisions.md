# Design decisions

- Project: ptgen app-core
- Version: 0.1.0
- Date: 2026-12-15

## DD-001 - Python with a stdlib-first design
Python 3.11+ (developed on 3.15.0) matches the existing knowledge-base tooling and the `ipaddress` requirement in the addressing skill. The core uses dataclasses, `ipaddress`, `json`, and `unittest` from the standard library.

## DD-002 - Only two runtime dependencies
`jsonschema` 4.26.0 for IR schema validation and `PyYAML` 6.0.3 for reading knowledge-base YAML. No Pydantic, web framework, database driver, HTTP client, or test framework was added. Tests use `unittest`.

## DD-003 - The IR is the contract, not a Python class hierarchy
IR documents are plain JSON validated against `knowledge-base/schemas/generation-ir.schema.json`. The topology engine builds dataclasses from a validated document. This keeps the IR serializable and LLM-provider independent.

## DD-004 - The knowledge base is the only capability source
`ptgen.catalogue` and `ptgen.config.capabilities` read `../knowledge-base` (override with `PT_KB_PATH`). A device, interface, or feature absent from the knowledge base is `unknown`, never assumed supported.

## DD-005 - Unknown is blocking, and unknown differs from empty
A device record with no interface inventory returns `None` (unknown), not an empty set (no interfaces). Rules that need unknown evidence emit a `SKIP` finding; they never pass silently.

## DD-006 - Planning is separated from command generation
`ptgen.networking` produces plans and findings only: subnets, VLANs, routes, OSPF parameters, DHCP scopes, NAT rules, ACL evaluations. `ptgen.config` turns approved intents into device sections and gates each intent on capability evidence.

## DD-007 - Capability gating is fail-closed
A configuration intent is emitted only when its capability status is `verified` or `documented`. `documented` emits a disclosure and a warning. `unknown`, `not_tested`, and `unsupported` block the intent with a structured error.

## DD-008 - Validation rules are pure functions over an explicit context
`ValidationContext` carries the IR, topology, and optional evidence (catalogue, entitlements, trunk policies, capacities, interface areas, configuration plan, target versions). Missing optional evidence yields `SKIP`. Rules never mutate the context.

## DD-009 - Structured findings instead of exceptions for expected failures
`Finding` carries code, severity, message, path, and details. Exceptions (`PTGenError` subclasses) are reserved for invalid callers, unsupported documents, and impossible operations.

## DD-010 - The requirements parser is deterministic and small
`ptgen.requirements` recognizes a constrained English subset with regular expressions. It never calls an LLM. Anything not recognized becomes an open question. It does not invent interfaces, links, gateways, DHCP servers, or OSPF router IDs.

## DD-011 - The exporter boundary cannot write
`PacketTracerExporter` returns `not_authorized`, `unsupported`, or `not_implemented`. It does not serialize bytes, use a reverse-engineered codec, or claim success. This is enforced by tests.

## DD-012 - Provider independence is enforced in the schema
`provenance.source_llm_provider` is `const: null` in the IR schema. A non-null value is a schema violation, with a semantic guard as defense in depth.

## DD-013 - Tests are reproducible with one command
`python run_tests.py` inserts `src` on the path and runs unittest discovery. No network, Packet Tracer, or environment variable is required for the offline test suite.

## DD-014 - Packet Tracer is not required to test the offline core
The core tests use fixtures and explicit test doubles. Packet Tracer acceptance is a separate layer documented in the knowledge base.
