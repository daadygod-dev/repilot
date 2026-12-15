# OUT-003 - Target Packet Tracer version is declared

- Severity: error
- Scope: every generation job and export manifest.
- Input: generation job.
- Preconditions: a job is about to start.
- Algorithm: `target_packet_tracer_version` must be a non-empty exact version string that appears in the compatibility matrix. Family labels such as "8.x" are rejected.
- Output: job ID, supplied version, reason.
- Suggested fix: choose an exact supported version.

## Tests
1. Version "9.0.1" present in the matrix: pass.
2. Version missing: fail.
3. Version "9.x": fail (family label).
4. Version "7.2.2" not in the matrix: fail with a request to add a test target.
5. Version from the browser is ignored when server policy sets another: fail the client override.
