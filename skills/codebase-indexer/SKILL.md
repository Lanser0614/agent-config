---
name: codebase-indexer
description: 'Find classes, methods, signatures, dependencies, entry points and candidate callers or callees in larger Git repositories. Use for «кто вызывает метод», «найди usages» or large-repository navigation where an index saves repeated source reads.'
---

# Codebase indexer

For small searches use rg. For repeated navigation in large repositories, use the local index when project rules permit it. Resolve the CLI relative to this skill (`scripts/agent-index`) or use the managed `~/.local/bin/agent-index` link.

```bash
agent-index status --project .
agent-index update --project .
agent-index find --project . CourierSalaryUseCase
agent-index callers --project . calculateSalary
agent-index callees --project . calculateSalary
agent-index dependencies --project .
```

Use `build` to force a fresh parse and `clear` to remove the index of the explicitly selected Git repository. `update` creates the first snapshot and reparses changed files, including working-tree edits. Confirm important matches and relationships in source before editing. Call edges are name-based candidates and imports are syntactic; Laravel facades, Laravel/Spring dependency injection, annotations, reflection, overloads and runtime dispatch require source verification.

The index stores local source metadata only, outside the repository, under `~/.cache/agent-config/projects`. Do not copy it into the harness, sync it, or send it to another service. Respect project instructions on sensitive source and use `--exclude` or `AGENT_INDEX_EXCLUDE` for project-specific paths. See the harness documentation for supported parsers and dependency setup.
