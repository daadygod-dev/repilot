# Acceptance testing plan

- Date: 2026-12-15
- Scope: verifying generated Packet Tracer `.pkt` and `.pka` artifacts
- Status: specification. No acceptance test has been executed.

## 1. Principle

Static validation proves the design is internally consistent. It does not prove that Packet Tracer accepts the file or that the network behaves correctly. Acceptance requires the exact Packet Tracer release to open the artifact and run the checks.

**No capability may be marked `verified` from a static test.**

## 2. Test layers

| Layer | What it proves | Requires Packet Tracer | Current state |
|---|---|---|---|
| L0 Schema | Objects have valid shape/types | No | Implemented for fixtures |
| L1 Static rules | Topology/addressing/services are consistent | No | 24 rules specified; 5 reference-executed |
| L2 Compatibility | Devices/features/version are evidenced | No | Policy implemented; catalogue incomplete |
| L3 Export preflight | Entitlement, credits, version, validation gates | Partly | Specified |
| L4 Packet Tracer acceptance | File opens and behaves correctly | Yes | None executed |
| L5 Regression | Previously accepted cases still pass | Yes | None executed |

## 3. Environment matrix

Record every run:

- exact Packet Tracer version and build;
- OS and architecture;
- `.pkt` or `.pka`;
- producing version and opening version;
- artifact SHA-256;
- fixture/test ID;
- screenshots/logs.

Target versions: 8.2.2, 9.0.0, 9.0.1. They are separate rows. A pass on one does not transfer to another.

## 4. Required verification areas

| Area | Static check | Packet Tracer acceptance check |
|---|---|---|
| Device placement | IR coordinates exist, are unique and inside the canvas policy | Device appears at the intended location in the workspace |
| Device connections | Link endpoints resolve; interface used once; media matches | Link exists, is the right cable type, and is up when expected |
| Interface assignments | Interface exists on the exact-version catalogue record | Correct port names and module bays in the device |
| IP addressing | Membership, overlap, gateway, duplicates | Addresses appear on the right interfaces; ping to gateway |
| VLANs | VLAN references; access/trunk consistency; no loops without STP | VLAN membership, trunk transit, inter-VLAN path |
| Routing | Next hop reachable; OSPF IDs/areas; expected route table | Route table matches; end-to-end reachability; failover |
| DHCP | Pool overlap, gateway, exclusions, relay path | Client gets the expected lease, gateway and DNS |
| NAT | Interface roles, match ACL, pool budget | Translation table entry; inside-to-outside and return traffic |
| ACLs | Order, shadowing, direction, wildcard | Permitted flow passes; denied flow is blocked |
| Configuration completeness | Every planned feature has a generated section; every device has base config | Running config matches the plan; no missing or rejected commands |
| Version compatibility | Exact version in matrix; device/feature evidence | Artifact opens in that exact version; behavior matches |
| Exported file integrity | Artifact exists, hash recorded, format and version declared | Reopen, save, close, reopen; topology persists; checksum unchanged when untouched |

## 5. `.pkt` acceptance procedure

1. Generate or save the artifact through the approved exporter.
2. Record SHA-256 and byte size.
3. Open it in the exact target Packet Tracer release.
4. Verify device count, model names, interface names, links, and placement.
5. Verify addressing and configuration in each device.
6. Run connectivity and service tests from the plan.
7. Save, close, reopen. Verify persistence.
8. Record screenshots, version, OS, artifact hash, and pass/fail per check.

## 6. `.pka` acceptance procedure

In addition to the `.pkt` steps:

1. Open the activity in Packet Tracer.
2. Verify instructions, initial network, answer network, and assessment configuration.
3. Verify the Activity Wizard password policy if set.
4. Run the assessment as a learner: complete, partial, and incorrect answers.
5. Verify scoring, feedback, reset, save/reopen, and locked features.
6. Record separate results for initial and answer networks.
7. Verify the `.pka` is not silently a `.pkt` and that partial formats are not reported as success.

## 7. Evidence record

```yaml
test_id: ACC-PT-9.0.1-PKT-001
packet_tracer_version: "9.0.1"
packet_tracer_build: "unknown"
os: "..."
output_format: pkt
producing_version: "9.0.1"
opening_version: "9.0.1"
artifact_sha256: "..."
topology_fixture: "..."
expected: "..."
actual: "..."
evidence_files: []
tester: "..."
date: "..."
status: pass | fail | blocked
```

## 8. Pass criteria

A test passes only when:

- the artifact opens in the exact target version;
- every declared check has an observed result;
- evidence is attached;
- no blocking discrepancy exists.

A test is `blocked` when Packet Tracer, licensing, or an artifact is unavailable. Blocked is not pass.

## 9. What can be automated

The official IPC API can open files, inspect the workspace, and run commands inside Packet Tracer. A future acceptance harness could:

- launch a dedicated PT instance;
- load the artifact;
- query devices and links;
- execute show commands and capture output;
- save and hash the result.

This requires an authorized deployment and a reviewed ExApp. No harness exists yet.

## 10. What runs today

`python tests/qa/run_kb_checks.py` executes L0 structural checks and a small set of L1 reference validators. Its report is `docs/test-report.md`. It does not execute L4 or L5.

## 11. No-claim policy

- Never report a blocked or unexecuted test as passing.
- Never transfer a result between Packet Tracer versions.
- Never claim `.pkt`/`.pka` validity from a schema check.
- Never claim a device capability from the help text alone.
