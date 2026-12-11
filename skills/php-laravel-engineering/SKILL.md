---
name: php-laravel-engineering
description: Use when implementing or reviewing PHP and Laravel code ("добавь Laravel endpoint", "устрани Eloquent N+1", "проверь Laravel queue worker or Octane singleton").
---

# PHP and Laravel engineering

Inspect Composer constraints and lockfile, platform overrides, runtime/CI images and nearby code. Use syntax and APIs supported by the deployed versions. For standalone PHP, use the existing PSR conventions, type contracts and autoloading. Validate input before relying on types; use enums, readonly objects and generics via PHPDoc where they make real constraints explicit.

- **HTTP change:** follow a neighboring route, request and policy. Validate accepted fields, authorize resource access and test the established status and response shape.
- **Eloquent list:** trace fields read by the resource and relationships loaded by the query. Verify query count for more than one row, and load only the relations and keys needed.
- **Long-lived worker or Octane:** find container bindings and runtime settings in providers, Composer and worker config. Trace singleton fields and captured objects for request, tenant or job state. Use a project-supported per-request/job lifetime or pass state per call. Exercise two jobs or requests in the same process with different identities.
- **Job side effects:** trace when the DB commit occurs relative to dispatch and how repeat execution is handled. Test what a duplicate changes.

Example: two jobs for different tenants use their own tenant IDs in one process. A singleton that captures the first request's tenant in its constructor would leak that state.

Read the relevant sections of [Laravel application boundaries](references/laravel.md) for HTTP, Eloquent and test details. Introduce a layer when it owns behavior, protects a boundary or follows an established convention.
