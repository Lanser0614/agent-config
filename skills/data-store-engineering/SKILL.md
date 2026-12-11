---
name: data-store-engineering
description: Work on SQL schema and query performance, live database migrations, transactional consistency, or Redis caching and coordination.
---

# Data store engineering

Confirm the actual engine, major version, isolation level and workload. Use [relational data and migrations](references/relational.md) for PostgreSQL, MySQL, queries and rollout changes. Use [Redis](references/redis.md) when Redis stores or coordinates data in the affected path.

Choose consistency mechanisms according to the invariant. Check existing unique constraints, conditional writes and row-level locks first. Use multi-write transactions when changes must commit together. Keep error and retry handling consistent with the project's database conventions.
