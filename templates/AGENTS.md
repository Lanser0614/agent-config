# AGENTS.md — {{PROJECT_NAME}}

Project instructions for AI coding agents. Global working rules come from the user's global AGENTS.md; this file holds only project facts and project-specific constraints. Replace every `TODO` with discovered facts; delete sections that do not apply.

## 1. Overview

TODO: what the service does, who uses it, main business capabilities.

## 2. Stack

{{STACK}}

## 3. Architecture

TODO: layers/zones (e.g. legacy `app/` vs modular `Module/`), main entry points, request flow (e.g. `FormRequest → DTO → UseCase → Resource`), where business logic lives.

## 4. Module boundaries

TODO: modules and what each owns; rules for cross-module access.

## 5. Business rules

TODO: invariants that must never break (money/history, idempotency, status flows, integration safeguards).

## 6. Coding conventions

TODO: only conventions that differ from or sharpen the existing code (naming, DTOs, strict types, enums, error format). Point to `.editorconfig` / formatter config instead of repeating it.

## 7. Database

TODO: engine, migration rules, transaction/locking conventions, query style, forbidden operations.

## 8. Tests

{{TEST_COMMANDS}}

Isolation: TODO (test DB/env file, fakes for queues and external HTTP).

## 9. Build

{{BUILD_COMMANDS}}

## 10. Format and static analysis

{{QUALITY_COMMANDS}}

## 11. Security

TODO: auth model, sensitive data, integrations that must never be called from tests, secret handling.

## 12. Documentation

TODO: what must be updated and where (`docs/`, ADRs, design docs, CHANGELOG.md, templates).

## 13. Definition of Done (project-specific)

TODO: additions to the global definition of done, e.g. CHANGELOG entry, API docs, migration rollback.
