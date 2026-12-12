# Changelog

## Unreleased

- The eval runner records and prints the CLI's own failure reason (`failure_details`, `sandbox_unavailable`) and prints the trial directory with a ready `aggregate.py` command.

- The eval runner reads `ANTHROPIC_API_KEY` and optional eval paths from a git-ignored `.env` in the repository root; added `.env.example`.

- Added `--repeat N` to the eval runner (alternating variant order, `report.json`) and `evals/aggregate.py` for pass rates, skill usage, median time and output tokens across trials.

- Added GitHub Actions CI that runs `make validate` and `make test` on Ubuntu and macOS for pushes to `main` and pull requests.

- Added opt-in parallel development guidance for native Codex and Claude Code subagents and worktree sessions, with separate authorization for integration and cleanup.

- Extended the paired eval runner to Claude Code with an isolated config and temporary skills plugin. Added independent scoring, non-paid runner tests and Laravel, Spring and TypeScript fixtures.

- Split post-implementation verification, standalone inspection, read-only review and browser checks. Engineering skills can be selected directly and now include concrete checks and examples.
- Index TypeScript class methods and their call edges; invalidate older snapshots. Document Kotlin grammar recovery and require all adapters in the separate `make test-full` target.
- Added five isolated, paired behavior evals for Codex.

- Added seven focused skills for PHP/Laravel, JVM/Spring, TypeScript, data stores, messaging and integrations, backend domains, and service runtime.
- Extended project discovery, implementation and review with task-level context, risk calibration and criteria for architectural safeguards. Added routing scenarios, local link and attribution validation, and isolation checks for the expanded catalog.
- Documented pinned upstream adaptations and preserved license notices in `docs/licenses/`.

- Codex: generic include list `codex-includes.txt` (or `AGENT_CONFIG_CODEX_INCLUDES`). Listed Markdown files are embedded into the managed block after RTK.md; duplicates and missing files are skipped; doctor fails on stale copies and relative paths and suggests the list for unresolved `@path` lines. Behavior without a list is unchanged.
- Portability: smoke test reads file modes with GNU `stat -c` and falls back to BSD `stat -f`, so `make test` passes on Linux as well as macOS.

- Added project-change-intelligence, browser-testing and codebase-indexer. Documented the upstream revision and MIT license.
- Expanded review, test, implementation, discovery and verification guidance while keeping skill routing task-driven.
- Added a managed indexer CLI, private incremental cache, YAML validation and optional parser/browser diagnostics.
- Expanded isolated installer and index fixtures, including link ownership, concurrent updates and corrupt snapshot recovery.

## 2026-12-09 — 0.2.0

- Codex: `~/.codex/RTK.md` is embedded into the managed block together with global AGENTS.md (Codex does not resolve `@imports`); refreshed by install/update; doctor fails when the copy is stale. The `rtk-owned` marker is not copied.
- Renamed skill `code-review` → `engineering-review` (no longer shadows Claude Code's built-in `/code-review`); doctor fails on collisions with Claude Code built-ins and Codex system skills.
- Global AGENTS.md: project instructions always win; project test/branch authorization rules are honored; never edit project instruction/test/CI/git config without an explicit request; no project context in global config.
- `project-discovery`: read-only, covers instructions and restrictions, modules, business constraints, commands, test-environment safety, conventions.
- `testing`: project test policy first, isolation check (no shared/production infra), never change project test configuration.
- Local git repository initialized (no commits, no remote); `.gitignore` covers session history and local agent state.

## 2026-12-09 — 0.1.0

- Global `AGENTS.md`: communication, autonomy, token economy, implementation, git, testing, safety, completion, short commands, skill routing.
- Six skills: implementation, testing, debugging, code-review, project-discovery, verification.
- Templates: project `AGENTS.md`, `CLAUDE.md` (`@AGENTS.md`), `SKILL.md`.
- Scripts: install, doctor (`--repo-only`, `--runtime`), update, uninstall, init-project, smoke-test; manifest-based ownership, backups, dry-run.
- Integration: Claude Code (`@import` block + skill symlinks), Codex (copy block + `~/.agents/skills` symlinks), OpenCode (when installed).
