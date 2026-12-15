# Device catalogue inventory

Status: 13 category-level records. Presence of each category is `documented` from the official Packet Tracer help (`SRC-PT-HELP-001`). Exact model names, interfaces, modules, and feature support are `unknown`. No record is eligible for automatic generation.

| Device ID | Category | File | Presence | Compatibility |
|---|---|---|---|---|
| PT-ROUTER-GENERIC | router | `devices/catalogue/routers.yaml` | documented | unknown |
| PT-SWITCH-GENERIC | switch | `devices/catalogue/switches.yaml` | documented | unknown |
| PT-MULTILAYER-SWITCH-GENERIC | multilayer switch | `devices/catalogue/switches.yaml` | documented | unknown |
| PT-PC-DESKTOP-GENERIC | PC | `devices/catalogue/end-devices.yaml` | documented | unknown |
| PT-LAPTOP-GENERIC | laptop | `devices/catalogue/end-devices.yaml` | documented | unknown |
| PT-SERVER-GENERIC | server | `devices/catalogue/servers.yaml` | documented | unknown |
| PT-ACCESS-POINT-GENERIC | access point | `devices/catalogue/wireless.yaml` | documented | unknown |
| PT-WIRELESS-ROUTER-GENERIC | wireless router | `devices/catalogue/wireless.yaml` | documented | unknown |
| PT-ASA-GENERIC | security appliance | `devices/catalogue/security-and-wan.yaml` | documented | unknown |
| PT-DSL-CABLE-MODEM-GENERIC | modem | `devices/catalogue/security-and-wan.yaml` | documented | unknown |
| PT-CLOUD-GENERIC | cloud | `devices/catalogue/security-and-wan.yaml` | documented | unknown |
| PT-HUB-GENERIC | hub | `devices/catalogue/security-and-wan.yaml` | documented | unknown |
| PT-BRIDGE-GENERIC | bridge | `devices/catalogue/security-and-wan.yaml` | documented | unknown |

## Coverage against the product requirement

Routers, switches, PCs, servers, wireless devices, and other relevant Packet Tracer device categories are represented.

## Exact 9.0.1 model inventory

`devices/packet-tracer-9.0.1-model-inventory.yaml` records the exact model names documented in the installed 9.0.1 help (16 routers, 9 switches, plus end devices, wireless, security, WAN, and interconnection devices) with integrated-port descriptions where the help states them. Model presence is `documented`; capability is still `unknown` and `not_tested`.

## Promotion policy

A record becomes usable only after hands-on capture in an exact Packet Tracer release: model name, interface inventory, modules, feature support, source IDs, and reproducible test IDs. See `devices/README.md` and `devices/catalogue/README.md`.

## Evidence caveat

"Documented" here means only that the device category is listed in the official help. It does not mean any interface or feature is known.
