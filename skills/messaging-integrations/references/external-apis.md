# External APIs and webhooks

- Verify the provider contract, auth, identifiers, status mapping, payload validation and response semantics. Set connection/request deadlines and honor rate limits and retry hints. Use bounded backoff for retryable failures when the operation is safe to retry.
- Treat timeout after dispatch as an unknown outcome. Look up the operation by stable provider/client reference or reconcile with authoritative records before retrying non-idempotent mutations. Track pending/terminal states and provide an operator recovery path where automation cannot resolve ambiguity.
- Verify incoming webhook signatures using the provider's signed representation and supported replay controls. Scope and deduplicate events, check ordering against current state and acknowledge only at a safe persistence boundary.
- Add a circuit breaker when repeated dependency failure threatens capacity or service health. Verify timeouts, mixed outcomes, duplicates, rate limits and mapping of nonretryable errors. Track correlation IDs and outcomes without retaining credentials or raw sensitive payloads.
