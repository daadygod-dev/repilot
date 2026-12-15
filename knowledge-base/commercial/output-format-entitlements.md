# Output-format entitlements

## Product rule

The platform's commercial plan controls access to output formats:

| Capability | Basic/free plan | Upgraded plan |
|---|---:|---:|
| Generate and export `.pkt` network files | Included | Included |
| Generate and export `.pka` activity files | Not included | Included |

This is a product-pricing decision made by the Packet Tracer generator service. It is **not** a statement that Cisco requires a paid Packet Tracer subscription to author `.pka` files.

## Enforcement requirements

1. Treat `.pkt` generation and `.pka` generation as separate entitlements.
2. The server must check the authenticated account's current entitlement before starting `.pka` generation.
3. The client may hide or disable the `.pka` option for basic users, but client-side UI checks are not security enforcement.
4. If a basic user requests `.pka` through a direct API call, reject the request before generation begins.
5. Return a stable machine-readable error code such as `PLAN_UPGRADE_REQUIRED`, plus an upgrade destination or next-step message.
6. Do not silently convert a requested `.pka` into `.pkt`. Ask the user to choose `.pkt` or upgrade.
7. A plan change must take effect according to the billing system's verified entitlement state. Do not trust a plan name supplied by the browser.
8. Keep plan names configurable. Do not hard-code labels such as Pro, Premium, or Business into generation logic.
9. Record entitlement decisions in audit logs without storing secrets or unnecessary personal data.

## API contract

A request may identify one or both output formats:

```json
{
  "target": "packet-tracer",
  "version": "9.0.1",
  "output": ["pkt", "pka"]
}
```

For each requested format, the backend checks the matching entitlement. If the request includes `pka` and the account lacks `pka_generation`, reject the request before any expensive generation work starts. If the user requests both formats, do not return a partial success unless the API explicitly documents and the user has accepted partial-output behavior.

Suggested error:

```json
{
  "error": {
    "code": "PLAN_UPGRADE_REQUIRED",
    "feature": "pka_generation",
    "message": "Pka activity-file generation requires an upgraded plan."
  }
}
```

## User experience

- Label `.pkt` as included in the basic plan.
- Label `.pka` as an upgraded-plan feature.
- Explain the distinction before the user submits the job.
- If access is denied, preserve the user's topology/request so they can upgrade and retry without rebuilding it.
- Never imply that upgrading guarantees a valid `.pka`; normal compatibility and validation gates still apply.

## Separation of concerns

Plan entitlement answers **whether the account may use the feature**. Technical validation answers **whether the generated file is structurally and functionally correct**. Both checks are required, and neither replaces the other.
