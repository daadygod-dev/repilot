# Validation specification

Validators are deterministic backend code, not prompt instructions. Each rule must have:
- stable rule ID;
- input schema and required fields;
- severity (`error`, `warning`, `info`);
- deterministic algorithm;
- actionable finding format;
- positive, negative and boundary tests;
- rule version and references, where applicable.

`error` blocks export. `warning` requires explicit policy handling. `info` is explanatory.
