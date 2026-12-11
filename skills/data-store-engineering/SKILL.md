---
name: data-store-engineering
description: Use when changing SQL queries, schema, transactions or Redis behavior ("добавь индекс PostgreSQL", "проверь миграцию MySQL", "исправь TTL Redis").
---

# Data store engineering

Confirm the actual engine, major version, isolation level and workload. Use [relational data and migrations](references/relational.md) for PostgreSQL, MySQL, queries and rollout changes. Use [Redis](references/redis.md) when Redis stores or coordinates data in the affected path.

- **Index or migration:** confirm engine/version and production rollout constraints from manifests, migration runner and schemas. Compare representative plans and inspect lock, rewrite and rollback risks. Report how the intended query and overlapping releases behave.
- **Concurrent writes:** reproduce two attempts at the same invariant. Look for a unique constraint or conditional write and check that retries respect the commit boundary.
- **Redis TTL or invalidation:** find the key, namespace and expiry policy in the client and config. Verify expiration, stale reads and outage behavior at the owning operation.

Example: for a large PostgreSQL table, verify whether the migration runner can execute a concurrent index build outside a transaction. A migration that runs that statement in its default transaction fails before creating the index.
