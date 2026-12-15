# Device catalogue index

Category-level Packet Tracer device records. Every record has:

- documented **presence** at category level (source `SRC-PT-HELP-001`), and
- **unknown** compatibility for exact models, interfaces, modules, CLI features, and per-version behavior.

A record with `unknown` compatibility is not eligible for automatic generation.

| File | Records |
|---|---|
| `routers.yaml` | `PT-ROUTER-GENERIC` |
| `switches.yaml` | `PT-SWITCH-GENERIC`, `PT-MULTILAYER-SWITCH-GENERIC` |
| `end-devices.yaml` | `PT-PC-DESKTOP-GENERIC`, `PT-LAPTOP-GENERIC` |
| `servers.yaml` | `PT-SERVER-GENERIC` |
| `wireless.yaml` | `PT-ACCESS-POINT-GENERIC`, `PT-WIRELESS-ROUTER-GENERIC` |
| `security-and-wan.yaml` | `PT-ASA-GENERIC`, `PT-DSL-CABLE-MODEM-GENERIC`, `PT-CLOUD-GENERIC`, `PT-HUB-GENERIC`, `PT-BRIDGE-GENERIC` |

## How to promote a record

1. Open the device in the exact Packet Tracer release.
2. Capture the exact model name, interfaces, slots, modules, and supported features.
3. Add source IDs and reproducible test IDs.
4. Set `compatibility_status` to `documented` or `verified` only with evidence.
5. Add a version-specific record under `devices/compatibility-record-template.yaml`.
6. Re-run `python tests/qa/run_kb_checks.py`.

Do not copy capabilities from real Cisco hardware specifications.
