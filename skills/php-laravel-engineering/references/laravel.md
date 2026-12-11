# Laravel application boundaries

## HTTP and dependency injection

- Use existing Form Requests or local validation conventions, authorize the operation and scope the query to the caller's allowed resources. Keep accepted fields explicit. Return API Resources and the application's response/error shape where already used.
- Inject real dependencies through constructors or action methods. Use the handler or exception configuration appropriate to the installed Laravel version. Preserve checked failure paths and avoid revealing internal exception messages.

## Eloquent and data

- Reuse scoped queries, relationships and model casts already in use. Measure query count when serializing lists; eager-load required relations and select the columns needed to hydrate them. Prefer bounded pagination and database-side aggregation.
- Let constraints protect invariants under concurrent writes. Use a DB transaction for changes with a shared commit boundary. Keep external I/O outside it unless the operation has a documented requirement. Review migration and rollout risks with data-store-engineering when schema changes affect live data.

## Events, jobs and tests

- Use existing events and jobs. Verify after-commit behavior when consumers need committed data; use stronger publication guarantees when loss after commit is unacceptable. Match retry, timeout and failure handling to existing queue configuration. Account for duplicate execution in jobs with side effects.
- Use the existing Pest or PHPUnit suite. Use feature tests at the HTTP boundary and narrower tests for isolated logic. Fakes belong at external boundaries and should preserve the path under test. Prefer configured Pint and PHPStan/Larastan commands and levels.
