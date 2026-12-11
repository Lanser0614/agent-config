# Redis

- Define whether keys are disposable cache, runtime limits or state with a correctness requirement. Check key namespace, tenant scope, TTL, invalidation, eviction policy and behavior when Redis is unavailable.
- For cache-aside reads, update/invalidate at the project's consistency boundary. Consider concurrent refresh, stale values, stampedes and hot keys with workload evidence.
- For atomic counters or state transitions, match the atomic operation or server-side script to the Redis topology and key placement. Treat locks as leases with ownership and expiry; a stale lock holder can still perform writes. Prefer a database invariant when the database owns the protected data.
- Test expiry and failure paths with the configured isolation. Avoid production key scans and unbounded operations.
