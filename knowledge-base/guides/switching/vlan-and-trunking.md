# Guide: VLAN and trunking design

## Concepts
- VLANs define Layer 2 broadcast domains.
- Access ports attach end devices to a VLAN.
- Trunk links carry multiple VLANs using a tagging mechanism such as IEEE 802.1Q.
- Inter-VLAN communication requires a Layer 3 function, such as router-on-a-stick or a multilayer switch, where supported.

## Generator rules
- Every access port must reference an existing VLAN.
- Every trunk must have an explicit allowed/native VLAN policy.
- Both ends of a trunk must have compatible settings.
- Do not assume a switch model supports every VLAN or trunking command.
- Verify model/version support before generating CLI configuration.

## Documented Packet Tracer support

The official help lists VLANs, 802.1Q, trunking, VTP, DTP, STP, RSTP, multilayer switching, EtherChannel, LACP, and PAgP. STP, RSTP, and multilayer switching are marked with substantial modeling limitations. Switch IOS is a simplified model.

Source: `SRC-PT-HELP-001`.

## Trunk policy record

```yaml
link_id: L1
device_a: SW1
interface_a: "G0/1"
device_b: SW2
interface_b: "G0/1"
encapsulation: dot1q
allowed_vlans: [10, 20, 30]
native_vlan: 99
evidence_status: unknown
test_ids: []
```

## Evidence
Use Packet Tracer device-specific help and reproducible tests before marking a switch feature verified. A configured trunk is not a verified trunk until a Packet Tracer acceptance test records both ends and a transit VLAN test.
