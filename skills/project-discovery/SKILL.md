---
name: project-discovery
description: Use when opening or starting work in an unfamiliar or rarely visited repository, before the first change in a session, or when asked to explain a project's architecture, stack, modules, rules, test commands or conventions. Read-only.
---

# Project discovery (read-only)

Build a compact, factual model of the repository before changing it. This skill never writes, renames or deletes project files, never changes git state, and never stores project knowledge in global configuration or global memory.

For a small change, inspect the applicable instructions, affected entry point and neighboring code. Reuse verified details from earlier in the session. For substantial implementation or review, use [context selection](references/context-selection.md) to classify the affected module and operation, assess risk and select specialist guidance.

## 1. Existing instructions (always first)

Read and obey, in this order: `AGENTS.override.md`, `AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`, root `SKILL.md`, `.claude/` (skills, rules), `.agents/skills/`, `.opencode/`, `.cursorrules`, `.github/copilot-instructions.md`, `CONTRIBUTING.md`, nested `AGENTS.md`/`CLAUDE.md` in the area you will touch.

Record explicitly:

- document priority the project defines;
- **workflow restrictions** (test runs need permission, branch questions, commit rules, required docs/TDD templates) — these override global defaults;
- documents the project says to read before changes.

## 2. Git state

`git status -sb`, current branch, `git log --oneline -10`. Note uncommitted user changes so you never mix or revert them.

## 3. Stack and versions

Manifests and lockfiles: `composer.json`/`composer.lock`, `package.json` + lockfile, `build.gradle(.kts)`/`settings.gradle*`/`gradle/libs.versions.toml`, `pom.xml`, `go.mod`, `Cargo.toml`, `pyproject.toml`. Version pins: `.nvmrc`, `.tool-versions`, `.php-version`, `.java-version`, Dockerfile `FROM`, CI images.

## 4. Architecture and modules

- Top-level layout (depth 2, excluding dependency/build dirs).
- Entry points: routes, controllers, `main`/`Application`, consumers/listeners, schedulers, CLI commands.
- Zones and module boundaries (e.g. legacy vs modular areas), namespaces/packages, which module owns which capability, the preferred request flow, cross-module rules.
- Architecture docs and ADRs: `docs/`, `adr/`, design documents, class maps.

After reading instructions, stack and design docs, use targeted search. For large repos, optionally check the local index with `agent-index status --project .` using codebase-indexer. Use an up-to-date index when it saves reads; refresh only if useful and permitted. Confirm important claims in actual source. Any index writes go into the private external cache.

## 5. Business constraints

Search docs and instructions for invariants: money/ledger/history rules, idempotency, audit logs, status flows, integration safeguards (payments, tax, delivery, Kafka/queues), data retention. Note them as hard constraints.

## 6. Commands

From project instructions, `Makefile`, composer/npm scripts, Gradle/Maven tasks, CI config: test (full and focused), format, lint, static analysis, coverage, build. Prefer what CI runs.

## 7. Test environment safety (inspect, do not change)

- Test config: `phpunit.xml`, `.env.testing` (key names and hosts only), `application-test.*`, `vitest/jest` setup, `docker-compose*.yml`, Testcontainers usage.
- Which DB, cache, queue, broker and external services tests use; whether they are in-memory/local/containerized or shared/remote.
- Whether external HTTP/brokers are faked in tests.
- Never print secret values; for URLs print only the host.

## 8. Local conventions

`.editorconfig`, formatter/linter configs, naming patterns, DTO/validation/error-format style, test style (base class, factories, naming) — confirmed from 2–3 representative files near the target area.

## Rules

- Targeted reads only: `rg --files`, `rg -l`, listings excluding `vendor`, `node_modules`, `build`, `target`, `dist`, `.gradle`, `storage`, caches. Stop once you know enough for the task.
- Never open `.env*` contents beyond key names/hosts (except `.env.example`), keys, credentials.
- Separate facts from assumptions.
- Record technology and architecture at the level where they apply. A dependency or business domain elsewhere in the repository is insufficient to activate its guidance.

## Output

Keep a session-only summary: affected module and operation, stack and versions, architecture, confirmed domain constraints, material risk and evidence, applicable project restrictions, checks and test isolation, and open assumptions. Share what the task or user needs.

Creating or updating project instruction files is a separate task: do it only when the user explicitly asks, never overwrite existing files, and propose diffs for existing ones.
