# Review, integration and cleanup

## Read-only handoff

For each result, compare the worker's report with `git status --short --branch`, its recorded base, actual diff, staged and untracked paths, and test outputs. A plain `git diff` misses untracked files. Review changes against the task's acceptance criteria. Compare overlapping files, public contracts, domain invariants, migrations and configuration across workers. Spot the combination that would fail even if each isolated test suite passed. Report which tasks are ready, blocked or awaiting user integration. Keep the completed worktrees intact.

## Authorized local integration

Inspect the target's Git status and current base again. Keep unrelated local changes, review any overlap, and preserve the source worktrees. Choose an authorized project workflow based on whether the changes are committed or only present in a worker checkout. For uncommitted changes, use an explicitly approved transfer that includes intended new files and checks for conflicts before applying. Obtain explicit permission before creating commits, merging or cherry-picking. Stop on unresolved conflicts with both sides preserved.

Run combined tests and checks in the authorized test environment after integration. Publishing, pushes and PRs remain a separate authorization.

## Authorized cleanup

Verify the worktree was created for this session and that no agent or process still needs it. Check Git status including untracked files and inspect ignored artifacts when they may hold work. Verify commits and source changes were integrated or otherwise preserved. Check native ownership and lock state with `git worktree list --porcelain`.

Use normal `git worktree remove <outside-path>` for an eligible, unlocked manual worktree only. Keep dirty, unintegrated, active or unrelated worktrees. Do not force removal, manually erase Git metadata or unlock a client-owned worktree just to make removal succeed. Do not delete a branch with unintegrated work; branch deletion and archiving need their own authorization. Respect the native retention and restore behavior described in [worktrees and native clients](worktrees.md).

## Parallel finish

For a new manual batch intended for combined integration and removal, use [worktrees.py](../scripts/worktrees.py) from this skill's installed directory. Run it in the intended target checkout. Read project rules first. Use a unique session ID and authorized new branch names. Never adopt unrelated or client-owned worktrees.

1. From a clean target, run `python3 <skill>/scripts/worktrees.py start SESSION BRANCH_A BRANCH_B`. Record the target and printed paths. The session record lives in the checkout's Git directory. Confirm actual roots, bases and worker isolation before dispatch. A partial setup failure leaves existing worktrees intact for inspection.
2. Review each worker's changes and commits. Stop workers, watchers and services using the directories. Confirm all intended changes are committed and the workers are released. The helper cannot detect idle processes. Never auto-stage files or remove ignored data to pass preflight.
3. Run `python3 <skill>/scripts/worktrees.py finish SESSION` for a preview. Confirm the checkout, target branch and worker tips. Only when authorized for local merges (including merge commits) and cleanup, repeat with `--apply --check COMMAND ARG...`. Supply a real project-approved combined check, for example `--check make test`. Never use a placeholder check. If no safe check exists, keep the worktrees.
4. Merges run sequentially. A conflict leaves Git's merge state for review. Failed checks leave integrated commits on the target. Never reset automatically. Resolve under project rules and run finish again. Cleanup checks ancestry and cleanliness again before normal removal. If interrupted, inspect remaining paths and report partial progress. Branches and remote refs stay intact.

## Separate stages

For helper-managed sessions use `status SESSION` even during conflicts. Use `integrate SESSION --apply` for authorized local merges, `verify SESSION --apply --check COMMAND ARG...` for the combined check and `cleanup SESSION --apply` for separately authorized cleanup. Omit `--apply` for a preview. Stop workers before mutation. Cleanup requires an exact match with the successfully verified target and worker commits. If blocked by ignored files, keep them and retry cleanup after review.

For finish or cleanup, only with explicit permission to discard inspected generated output, pass one `--allow-artifact NAME` per fully ignored root directory before `--check`. Supported names are vendor, node_modules, .gradle, build and target. Permission covers those names across all workers. Inspect each tree first. Preserve unknown files. Filename guards cannot detect arbitrary user data.

## Context Mode

When available, use worktree-scoped searches and unique source labels per worker. Record actual MCP session IDs and source labels in the handoff. Keep Git operations independent of MCP. For a separate explicit Parallel context cleanup request, verify ownership and completion first. Call ctx_purge once per authorized session ID (session field, events only) and separately per verified unique source label (source field, project-wide label matching). Never guess IDs from Git paths, purge shared labels or pass project=true. If unavailable or ambiguous, report what was retained. Report the actual tool results separately from Git cleanup.
