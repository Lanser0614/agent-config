---
name: backend-domain-engineering
description: Use when changing money, booking, order or access invariants ("исправь двойное начисление бонуса", "добавь возврат", "проверь изоляцию tenants", "предотврати двойное бронирование").
---

# Backend domain engineering

Identify the operation and its invariants from project rules, schema, callers and tests. Apply the checks for the affected boundary.

- **Bonus, payroll or payment:** trace the stable operation identity, monetary representation and write boundary. Replay the same operation and verify the final amount and count of effects. If overlapping writes are possible, verify two writers against the actual uniqueness or locking mechanism. Keep the established audit and historical calculation rules.
- **Order or reservation:** list supported state transitions and find the authoritative record. Test the contested transition or competing claims and assert only allowed outcomes.
- **Permission or tenant boundary:** find each entry point and authoritative ownership rule. Exercise an authorized caller and an unauthorized or cross-tenant caller, and verify any required audit.
- **Ordinary CRUD or architecture choice:** match local route, error and data constraints. Require a concrete invariant or failure before adding infrastructure.

Example: repeating an approved bonus operation leaves one posting and the original exact amount. A pre-check for an existing bonus followed by an unprotected insert can still double-credit concurrent requests.

Read only the relevant reference for further detail.

| Operation | Reference |
|---|---|
| CRUD/REST, MVP/internal tools or legacy maintenance | [Application profiles](references/application-profiles.md) |
| Fintech, banking, payments, refunds, payroll or monetary calculations | [Money and payments](references/money-and-payments.md) |
| Orders, delivery, e-commerce or reservation state | [Lifecycle and reservations](references/lifecycle.md) |
| Permissions, sensitive data, administration or multi-tenancy | [Access and audit](references/access-and-audit.md) |
| Architectural or reliability pattern under consideration | [Pattern selection](references/patterns.md) |

For event delivery and external provider behavior, use messaging-integrations. For high-load changes, use service-runtime-engineering and data-store-engineering where the measured bottleneck warrants them. A profile applies within the affected boundary and can compose with another profile when the same operation crosses both.
