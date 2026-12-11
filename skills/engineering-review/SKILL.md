---
name: engineering-review
description: Use when asked to review code, a diff, a branch, a merge/pull request or newly implemented changes for bugs, security, performance and maintainability ("проверь код", "сделай ревью", "review").
---

# Engineering review

Find real defects with concrete impact. Do not modify code unless asked.

## Scope

Default: the current uncommitted diff (`git diff`, `git diff --staged`), or the range/PR the user names (`git diff <base>...HEAD`). Read surrounding code and project instructions for the touched area before judging.

## Five review axes

1. **Correctness.** Trace behavior, invalid domain states, boundary cases, failure paths, contracts and API compatibility. Check transactions, atomic state transitions, races, retries, idempotency and after-commit dispatch. Verify tests assert meaningful behavior.
2. **Readability and simplicity.** Look for unnecessary abstractions, pass-through wrappers, repeated business logic, and conditionals scattered across layers. Identify a concrete maintenance or correctness cost.
3. **Architecture.** Check ownership, direction of dependencies, and boundaries against the project's conventions. Inspect migrations, compatibility during rollout, and observability where these affect the change.
4. **Security.** Verify authentication, object-level authorization, validation, query safety and handling of sensitive data.
5. **Performance.** Look for N+1 queries, unbounded fetches, scans, resource leaks and blocking operations in hot paths.

For ordinary review, follow the diff and impacted paths. For a requested or risk-driven audit, trace cross-module and operational implications with additional evidence. File or diff size alone is insufficient for a finding.

Use project-discovery's context selection for material changes. Assess task risk from the affected operation, then review the relevant domain and technology boundaries. A high-risk area can warrant deeper checks even in a one-line diff. In simplicity findings, name the maintenance cost and the existing convention or framework feature that can meet the requirement. Preserve abstractions used by existing callers.

## Severity

- **Critical**: security hole, data loss/corruption, money or production outage risk.
- **High**: incorrect behavior in a main path, broken contract, missing authorization, concurrency bug.
- **Medium**: edge-case bug, missing important test, performance issue under realistic load.
- **Low**: minor maintainability issue with clear benefit.

## Report format

For each finding: severity, `path:line`, problem, impact, suggested fix. Order by severity. End with a one-line verdict.

## Rules

- Do not invent issues; verify each one in the code. Mark uncertain findings as such.
- No style comments when the code follows project conventions.
- If nothing significant is found, say so.
