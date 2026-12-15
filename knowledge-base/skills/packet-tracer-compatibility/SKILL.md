---
name: packet-tracer-compatibility-check
description: Check requested devices, protocols, commands and features against versioned Packet Tracer evidence before generation.
---

# Skill: Packet Tracer compatibility

## Objective
Prevent unsupported real-IOS assumptions from entering generated Packet Tracer designs.

## Procedure
1. Read target Packet Tracer version from manifest.
2. Resolve each requested device to an exact catalogue record.
3. Resolve each required feature to a compatibility record for that device and version.
4. Reject `unsupported` and `unknown` features from automatic generation.
5. For `documented` features, disclose that project-level runtime verification is pending.
6. For `verified` features, require a linked test result with environment details.
7. Emit a compatibility report listing accepted, blocked and unverified requirements.

## Non-negotiable rules
- A Cisco IOS command being valid on real hardware does not prove it works in Packet Tracer.
- A protocol being listed in a general Packet Tracer datasheet does not prove support on every model.
- Never fabricate test evidence or upgrade a status from `documented` to `verified` without a reproducible test.
