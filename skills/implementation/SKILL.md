---
name: implementation
description: Use when implementing specified new behavior or finishing an agreed change ("сделай", "sdelay", "qil", "добавь", "доведи до конца"). For a failure or regression, start with debugging.
---

# Implementation

Deliver the smallest correct change that fits the existing codebase, then prove it works.

## Workflow

1. Pin down the requested outcome and the observable behavior that must change.
2. Read the relevant project instructions (`AGENTS.md`, `CLAUDE.md`, project skills, the docs/ADR/design they point to for this area).
3. Locate the affected code with targeted search. Load specialist guidance directly when the affected stack or operation is clear. Use project-discovery if missing project context can change the design, risk assessment or verification.
4. Note local conventions: layering, naming, DTO/validation style, error handling, test style.
5. Check usages and dependents of anything you will change (callers, events, jobs, API consumers, migrations).
6. Implement the smallest correct solution in the style of the surrounding code.
7. Keep behavior outside the requested change identical.
8. Add or update tests for the changed behavior (see the `testing` skill when needed).
9. Run permitted checks at the depth warranted by the risk and project rules. For high-risk changes, exercise relevant retries, partial failures, concurrent updates or recovery in an isolated environment.
10. Review your own diff before reporting.

## Rules

- **Architecture boundaries**: put code in the module/layer that owns the capability. Do not move code between legacy and modular areas or introduce a new pattern where a stable local one exists.
- **API compatibility**: keep request/response shapes, status codes, field names, event payloads and public signatures unless the change explicitly requires otherwise. Additive changes over breaking ones.
- **Transactions**: wrap multi-step writes that must stay consistent. Dispatch events/jobs after commit when consumers read the written data. No external HTTP calls inside open DB transactions unless the area already does it deliberately.
- **Error handling**: reuse the project's exception types and error format. Fail explicitly; no silent fallbacks or swallowed exceptions. Keep existing logging and metrics.
- **Concurrency**: consider parallel requests, duplicate deliveries and retries. Use existing locking, unique constraints or optimistic checks rather than inventing new ones.
- **Idempotency**: jobs, listeners, webhooks and consumers must tolerate re-delivery. Keep existing idempotency keys, `tries`/`timeout`/`backoff`, retry limits and reconnect logic.
- **Performance**: avoid N+1 (eager load what responses use), unbounded queries, loading large collections into memory, and per-item remote calls in loops.
- **Security**: validate input at the boundary, keep authorization (including object-level) on every entry point, use parameterized queries, never log secrets, tokens, card data, OTPs or full phone numbers.
- **Data model**: no new tables, columns, enums or relations unless the task needs them; migrations must be reversible.
- **History-sensitive domains** (money, audit, ledgers): follow the project's rules; prefer compensating records over overwriting facts.

Remove complexity at its source. Prefer direct code and existing canonical helpers over pass-through wrappers. Check for duplicate business logic and minimize new concepts. During cleanup preserve observable behavior, including atomic updates and idempotent retries. Use additional quality tools only when requested or required by the project.

Before adding a dependency, layer, interface, factory or architectural pattern, identify the current failure mode or business requirement it solves. Compare it with existing code and framework capabilities, and account for maintenance and test cost. Keep established abstractions that serve real callers. Use the pattern decisions in backend-domain-engineering when the choice materially affects the design.

## Done when

The requested behavior works, surrounding behavior is unchanged, tests cover the change, checks were actually run, and the diff contains nothing unrelated.
