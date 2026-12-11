# Access control, tenant isolation and audit

Apply this profile to permission changes, authentication, privileged mutations, sensitive personal data, tenant-scoped data or explicit audit requirements.

- Check authentication, default-deny action authorization and object ownership on every relevant path, including async workers, exports and admin bypasses. Verify tenant scope in lookups, cache keys, uniqueness boundaries and event consumers. For SaaS subscriptions and usage limits, check who owns lifecycle, entitlements and billing state.
- Keep operational logs for failures and service correlation. Security events record access, denied actions and sensitive control changes for detection. Business audit preserves accountable changes for reconstruction. Use the existing systems and retention/access policy for each purpose.
- Where audit is required, capture actor, action, target, time, outcome and safe references to the version or change. Protect integrity and reader access. Decide what happens if audit recording fails according to the business or security invariant. Minimize and redact sensitive payloads, never log credentials or payment secrets.
- Test unauthorized mutations, cross-tenant reads and writes, privilege changes, redaction and completeness of required events. Keep the controls scoped to the affected action.
