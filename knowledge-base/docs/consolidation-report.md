# Consolidation report

Date: 2026-12-15
Consolidated version: 0.4.0

## 1. Inputs and integrity

The three supplied archives were inspected before extraction and preserved unchanged in `archives/`.

| Archive | Size (bytes) | Entries | Internal root | SHA256 |
|---|---:|---:|---|---|
| `packet-tracer-knowledge-base-v0.1.zip` | 16921 | 23 | `packet-tracer-knowledge-base-v0.1` | `F3ED75EFB550B150DD5461E6643D2B7F392AA8B1AD92190E9AC728230E67F52C` |
| `packet-tracer-knowledge-base-v0.3.zip` | 6875 | 9 | `packet-tracer-knowledge-base-v0.2` | `ACF9576173278C7FD0689FF0E6CEC872E7D7208A0F493011FA2D30223F820C6D` |
| `packet-tracer-knowledge-base-opencode-starter.zip` | 34017 | 57 | `packet-tracer-knowledge-base-starter` | `22C7B86E7D9AC6DDEAE72C2A13785EE54EE2570E057CD49834098D40B0BB0806` |

Hashes are reproducible with `Get-FileHash <archive> -Algorithm SHA256` and are recorded in `archives/ARCHIVE-PROVENANCE.txt`.

## 2. Version relationship

- **v0.1** is the base: architecture, four schemas, four skills, three guides, four validation rules, one fixture, source register, testing policy.
- **v0.3** is a delta archive whose internal folder is named `v0.2`. It adds compatibility policy, the version matrix, the compatibility test plan, feature entitlements, output-format entitlements, `.pka` release gates, a device compatibility template, and entitlement test cases.
- **opencode-starter** is a consolidated superset: all v0.1 files, all v0.2 delta files, the v0.3 commercial-credit policy, and extra agent-facing files. File hashes match the other archives byte-for-byte for every shared file except `manifest.yaml`.

There was no standalone v0.2 ZIP. The v0.2 content was recovered from the v0.3 archive and confirmed against the starter.

## 3. Merge method

1. Listed every archive entry without extracting.
2. Extracted each archive into an isolated temporary directory.
3. Compared every file by relative path and SHA256.
4. Read every unique file in full.
5. Selected the starter as the merge baseline because it is the newest complete snapshot, not because of its name.
6. Copied the baseline into `knowledge-base/`, then added missing artifacts and updated conflicting metadata.
7. Verified that no source file was dropped: the consolidated tree contains every unique path from all three archives.

## 4. Conflicts resolved

| Conflict | Resolution |
|---|---|
| Starter `manifest.yaml` version `0.2.0` vs v0.1 README | Consolidated version set to `0.4.0`; history recorded in `changelog.md` |
| v0.3 archive root named `v0.2` | Treated as the v0.2 delta; documented here and in the audit |
| `supported_outputs` includes `pka` while `.pka` needs an upgraded plan | Distinguished technical scope from commercial entitlement |
| v0.1 manifest had `target_packet_tracer_version: null`; v0.2 added three targets | Kept the three exact targets, all `not_tested` |
| README said "v0.1" | Rewritten |

No useful content was overwritten. Existing files that were not conflicting were preserved verbatim; files requiring expansion were extended rather than replaced.

## 5. Final structure

`docs/`, `skills/`, `guides/`, `validations/`, `devices/`, `compatibility/`, `schemas/`, `commercial/`, `sources/`, `tests/`, plus `archives/` and the root governance files (`AGENTS.md`, `README.md`, `manifest.yaml`, `changelog.md`).

## 6. Work added

- 11 new skills (15 total), 11 new guides (14 total), 16 new validation specifications (20 total).
- Device catalogue records for 13 documented Packet Tracer device categories, all with unknown interface/feature capability.
- Seven commercial contracts: plan configuration, generation job, credit reservation, usage ledger, entitlement decision, plus the detailed accounting and enforcement specifications.
- Automated QA covering 15 structural check groups; results in `docs/test-report.md`.
- Audit, consolidation report, inventories, unverified-capabilities register, and open-decisions register.

## 7. Evidence boundaries

No Packet Tracer release was available in this environment. No `.pkt` or `.pka` file was opened. No device interface or CLI command was tested. All Packet Tracer-specific capability records remain `unknown` or `not_tested`. The only Packet Tracer claims recorded are ones directly documented in the official help pages cited in `sources/source-register.md`.

## 8. Open decisions

See `docs/open-decisions.md`. Credit allowances, operation costs, reset method, overage, and refund policy remain unset on purpose.
