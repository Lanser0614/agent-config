# Pattern selection

Use the simplest mechanism that meets a confirmed invariant or requirement. A dependency, domain label or framework alone is insufficient evidence. Preserve existing patterns that already serve their purpose.

| Pattern | Use when |
|---|---|
| Business audit trail | A financial, privileged, regulated or otherwise designated action requires attributable history. See [access and audit](access-and-audit.md). |
| Idempotency | Repeating the operation can produce a harmful or incorrect effect. |
| Transaction | The invariant spans writes that must commit or roll back together. |
| Transactional outbox | A business DB write and event publication must remain consistent through crashes and retries. |
| Double-entry ledger | The system owns accounting/ledger responsibilities and must enforce balanced postings. |
| Distributed locking | Ownership spans processes and constraints, conditional writes and single-owner processing cannot meet the invariant. Check expiry, stale owners and fencing. |
| DDD | Complex domain invariants need explicit modeling and boundaries with meaningful ownership. |
| CQRS | Independent read/write models solve a demonstrated scaling, query or business separation problem. |
| Event sourcing | Event history is the required source of truth, with defined replay, evolution and correction semantics. |
| Saga | A distributed business operation needs resumable coordination and business-defined compensation. |
| Circuit breaker | Recurring dependency failures threaten reliability or exhaust shared resources. |
| Distributed tracing | Diagnosis needs causal visibility across multiple services. |
| Contract testing | Independently deployed producers and consumers need compatibility checks across releases. |
| Performance testing | A material throughput, latency or resource impact needs measurement against a realistic baseline. |
