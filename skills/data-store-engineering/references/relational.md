# Relational data and migrations

- Use actual cardinality and plans from an authorized representative environment. Verify joins, column order in composite indexes, sort/pagination behavior and write overhead. Use an execution plan that runs the query only where execution is safe.
- Model uniqueness and referential integrity in the schema where they protect business behavior. Identify existing data that would violate the new constraint and plan repair before enforcement.
- For large tables, check lock modes and duration, table rewrites, replica lag, disk and rollout compatibility. Use additive changes and bounded, resumable backfills when old and new application versions overlap.
- For PostgreSQL, evaluate concurrent index creation and its nontransactional migration requirement, plus cleanup for invalid indexes after failure. For MySQL, check the exact engine/DDL algorithm, metadata locks and online DDL support. Use the project's migration runner and version-specific documentation.
- Verify plan improvement, prevented duplicates, interruption/restart and old/new version compatibility as applicable. Include a rollback or forward recovery path when a reversal could lose data.
