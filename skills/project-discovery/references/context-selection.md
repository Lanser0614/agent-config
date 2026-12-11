# Select engineering guidance

Begin with intent: implementation, debugging, review, testing or verification. Follow the project instructions first. For a substantial change, classify at three levels, using only evidence relevant to the task.

| Level | Evidence | Decision |
|---|---|---|
| Project | Root and module manifests, lockfiles, toolchain, dependency management, deployment descriptors and CI | Confirm language/framework versions, DB, ORM, cache, broker, test framework and deployment target. A declared dependency alone does not identify the active integration. |
| Module | Routes, entry points, dependencies, schemas, ADRs and neighboring tests | Identify CRUD/REST, monolith or modular monolith, services, event handlers, workers, schedules, CLI or legacy boundaries. Confirm which component owns the data and side effects. |
| Task | Requested behavior, affected call paths, business rules, state transitions and consumers | Identify all relevant domains and invariants at the operation level. A payroll workflow and a public courier listing can coexist with different safeguards. |

Record the evidence and any material uncertainty in the session. When unknown, keep current architecture, assume external dependencies are live until isolation is established, and verify the fact that would change the decision. Clarify only if an unresolved assumption can make the change unsafe or materially incorrect.

## Risk and verification

Choose the highest evidenced consequence in the affected operation. Keep the classification brief.

| Risk | Evidence | Verification depth |
|---|---|---|
| Low | Reversible, confined change with a stable contract and no sensitive data or side effects | Read the normal entry point and its neighbors. Use focused behavior checks where relevant. |
| Medium | Public contract changes, ordinary concurrent writes, bounded integration effects, message handling or significant query volume | Check callers, failure paths and compatibility. Exercise the affected boundary in an isolated environment when project rules allow. |
| High | Money/payroll mutations, access-control changes, sensitive data, irreversible effects, ambiguous external outcomes, distributed consistency, high-load paths or live database rollout risks | Trace invariants, side effects and race/retry windows. Verify the relevant failure and recovery paths with focused tests and evidence. |
| Critical | Plausible material financial loss, tenant escape, irreversible data loss or widespread production outage | Establish safe failure, recovery and rollout constraints before proceeding with dependent decisions. Follow existing authorization and verification rules for sensitive or irreversible actions. |

## Routing

Load a specialist only when the change needs its guidance. For several matching signals, read the specific references for the affected boundaries and reuse verified context.

| Evidence in the change | Skill |
|---|---|
| PHP or Laravel runtime, framework behavior or idioms | [php-laravel-engineering](../../php-laravel-engineering/SKILL.md) |
| Java, Kotlin or Spring Boot runtime, APIs or build/test fixtures | [jvm-spring-engineering](../../jvm-spring-engineering/SKILL.md) |
| TypeScript contracts, type checking or runtime validation | [typescript-engineering](../../typescript-engineering/SKILL.md) |
| SQL plans, DB schema, migrations, transactions or Redis semantics | [data-store-engineering](../../data-store-engineering/SKILL.md) |
| Broker, Kafka, queue, webhook or external API side effects | [messaging-integrations](../../messaging-integrations/SKILL.md) |
| Domain invariants, sensitive operation, API design or a choice of architectural pattern | [backend-domain-engineering](../../backend-domain-engineering/SKILL.md) |
| Container, deployment, capacity or runtime diagnostics | [service-runtime-engineering](../../service-runtime-engineering/SKILL.md) |

Example routes: a basic Laravel CRUD action uses the PHP/Laravel guidance and existing project conventions. Payroll adds the money profile. A Spring MVC consumer keeps MVC and adds messaging guidance for delivery semantics. A difficult case can use several references because each covers a different boundary.
