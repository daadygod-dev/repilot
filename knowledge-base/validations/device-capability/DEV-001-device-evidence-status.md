# DEV-001 - Device evidence status permits generation

- Severity: error
- Scope: every device selected for automatic generation.
- Input: topology object and device catalogue records.
- Preconditions: a device is referenced by the topology.
- Algorithm: the catalogue record must exist; `compatibility_status` must be `verified` or `documented`; if `verified`, at least one test ID must be linked; if `documented`, the report must disclose pending runtime verification.
- Output: device ID, status, missing evidence.
- Suggested fix: capture a catalogue record and test it, or choose an evidenced device.

## Tests
1. Device with `documented` status: pass with disclosure.
2. Device with `verified` status and test ID: pass.
3. Device with `verified` status but no test ID: fail.
4. Device with `unknown` status: fail.
5. Device with `unsupported` status: fail.
6. Device not in the catalogue: fail.
