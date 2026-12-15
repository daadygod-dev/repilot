# Guide: Packet Tracer version compatibility

## Principle
Compatibility is exact-versioned. "8.x" and "9.x" are discovery labels, not proof that every release behaves the same.

## Target versions
The product requirement is to support 8.x.x and 9.x.x. The initial exact test targets are 8.2.2, 9.0.0, and 9.0.1. Do not infer support for 8.0, 8.1, 8.2.0, 8.2.1, or future 9.x releases without testing.

## Documented file compatibility behavior
- Newer Packet Tracer files are not forward-compatible with older releases.
- Older files generally open in newer releases, but behavior is not guaranteed.
- Files using scripts or web content from 7.2.2 or earlier may behave differently in 7.3.0 and later.
- A file opening is not proof that the network behaves correctly.

Source: `SRC-PT-FAQ-001`.

## Compatibility dimensions
Record per exact version:
1. Application launch and reported version.
2. Device presence in the palette.
3. Interface names and counts.
4. Modules and slots.
5. Feature/protocol support per device.
6. CLI command acceptance and resulting configuration.
7. `.pkt` open, save, close, reopen.
8. Link, placement, and interface persistence.
9. Simulation behavior and connectivity.
10. `.pka` open, assessment, reset, and scoring.

## Status values
`verified`, `documented`, `unsupported`, `unknown`, `not_tested`.

Only `verified` may be presented as tested. Every version row starts `not_tested`.

## Release gate
A release may claim support for an exact version only after the required test suites pass. Family-level marketing must publish the exact tested versions and qualify untested releases.

## Related
- `compatibility/compatibility-test-plan.md`
- `compatibility/version-matrix.yaml`
- `skills/packet-tracer-compatibility/SKILL.md`
- `skills/export-readiness/SKILL.md`
