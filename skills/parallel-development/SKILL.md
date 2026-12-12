---
name: parallel-development
description: Use when explicitly asked to parallelize or delegate engineering work, use separate worktrees, or inspect, review, integrate or clean up their results (сделай параллельно, ispolzuy subagents, sdelay v worktree, parallel bajar, parallel status).
---

# Parallel development

Standard development uses one primary implementation agent on the current checkout. Enable the requested parallel workflow only on explicit instruction. Apply organization and project rules first. Read-only delegation and parallel execution alone grant no authority to create a worktree or branch. A request to implement in separate worktrees covers the required local checkouts and task branches when project rules allow.

## Run the requested workflow

When the user requests combined integration and cleanup, use the [session helper](references/integration.md#parallel-finish) from the start. A single explicit request may cover local merges including merge commits and cleanup after checks. Worker commits and publishing still require permission.

1. Confirm the repository, relevant project instructions, scope and authorizations. Decide which tasks are independent, dependent or conflicting. Common API contracts, migrations, test services or invariants can require serial work even when file paths differ.
2. Use native read-only specialists for explicitly delegated research or review when useful. Give each parallel implementation worker an isolated, verified writable checkout and a bounded task contract. When the client cannot provide that access, use separate native sessions in authorized checkouts, or sequence the work. See [worktree setup and client capabilities](references/worktrees.md).
3. Keep at most three active implementation workers by default, bounded by actual need and client limits. Follow an explicit user limit within those constraints. Keep coordination with the primary agent and avoid recursive spawning. See [task contracts, roles and test isolation](references/coordination.md).
4. Collect reports and inspect the actual worktrees and diffs. Verify each acceptance criterion and actual check results. Surface shared-contract, migration and semantic conflicts before stating integration readiness. Leave work available where it was produced. See [review, integration and cleanup](references/integration.md).

## Routing

| Request | Action |
|---|---|
| Parallel development or worktree implementation | Apply the workflow above with the requested isolation. |
| Use subagents for analysis | Give read-only tasks and consolidate evidence in the primary session. |
| Parallel status | Report task, worker, base, path, branch, verification and blockers. |
| Parallel review | Inspect worker diffs read-only and report findings with paths and lines. |
| Parallel integrate | Use the authorized local integration method and run combined checks. Commits and publishing require their own authorization. |
| Parallel verify | Run the approved combined check on integrated session commits and record their exact IDs. |
| Parallel cleanup | Remove only eligible, session-owned worktrees after verifying the work is preserved. Keep dirty, active or unintegrated work. |
| Parallel finish / объедини и удали папки | Follow [Parallel finish](references/integration.md#parallel-finish). For authorized manual batches use the helper from setup through combined checks and removal. |
| Parallel context cleanup | Follow the separate [Context Mode procedure](references/integration.md#context-mode). |
