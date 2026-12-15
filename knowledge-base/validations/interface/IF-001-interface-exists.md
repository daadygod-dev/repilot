# IF-001 - Interface exists on the device

- Severity: error
- Scope: every interface reference in links and configuration plans.
- Input: topology object and device catalogue records.
- Preconditions: a link or configuration references a device interface.
- Algorithm: the interface name must exactly match an interface (or module-provided interface) in the device's catalogue record for the target Packet Tracer version.
- Output: device, interface, link or configuration reference.
- Suggested fix: use an existing interface or add the correct module/device after evidence capture.

## Tests
1. Interface listed in the catalogue record: pass.
2. Interface not listed: fail.
3. Interface case differs from the catalogue name: fail (exact match required).
4. Interface exists only in a different Packet Tracer version: fail for the target version.
5. Module interface present after the module is declared: pass.
