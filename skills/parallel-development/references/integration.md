# Review, integration and cleanup

## Read-only handoff

For each result, compare the worker's report with `git status --short --branch`, its recorded base, actual diff, staged and untracked paths, and test outputs. A plain `git diff` misses untracked files. Review changes against the task's acceptance criteria. Compare overlapping files, public contracts, domain invariants, migrations and configuration across workers. Spot the combination that would fail even if each isolated test suite passed. Report which tasks are ready, blocked or awaiting user integration. Keep the completed worktrees intact.

## Authorized local integration

Inspect the target's Git status and current base again. Keep unrelated local changes, review any overlap, and preserve the source worktrees. Choose an authorized project workflow based on whether the changes are committed or only present in a worker checkout. For uncommitted changes, use an explicitly approved transfer that includes intended new files and checks for conflicts before applying. Obtain explicit permission before creating commits, merging or cherry-picking. Stop on unresolved conflicts with both sides preserved.

Run combined tests and checks in the authorized test environment after integration. Publishing, pushes and PRs remain a separate authorization.

## Authorized cleanup

Verify the worktree was created for this session and that no agent or process still needs it. Check Git status including untracked files and inspect ignored artifacts when they may hold work. Verify commits and source changes were integrated or otherwise preserved. Check native ownership and lock state with `git worktree list --porcelain`.

Use normal `git worktree remove <outside-path>` for an eligible, unlocked manual worktree only. Keep dirty, unintegrated, active or unrelated worktrees. Do not force removal, manually erase Git metadata or unlock a client-owned worktree just to make removal succeed. Do not delete a branch with unintegrated work; branch deletion and archiving need their own authorization. Respect the native retention and restore behavior described in [worktrees and native clients](worktrees.md).
