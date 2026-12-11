---
name: backend-domain-engineering
description: Choose backend safeguards for payments, payroll, bookings, fulfillment, tenant isolation, sensitive administration, API design or architectural decisions.
---

# Backend domain engineering

Identify the operation and its invariants from project evidence. Read only the relevant sections.

| Operation | Reference |
|---|---|
| CRUD/REST, MVP/internal tools or legacy maintenance | [Application profiles](references/application-profiles.md) |
| Fintech, banking, payments, refunds, payroll or monetary calculations | [Money and payments](references/money-and-payments.md) |
| Orders, delivery, e-commerce or reservation state | [Lifecycle and reservations](references/lifecycle.md) |
| Permissions, sensitive data, administration or multi-tenancy | [Access and audit](references/access-and-audit.md) |
| Architectural or reliability pattern under consideration | [Pattern selection](references/patterns.md) |

For event delivery and external provider behavior, use messaging-integrations. For high-load changes, use service-runtime-engineering and data-store-engineering where the measured bottleneck warrants them. A profile applies within the affected boundary and can compose with another profile when the same operation crosses both.
