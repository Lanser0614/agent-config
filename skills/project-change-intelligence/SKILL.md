---
name: project-change-intelligence
description: 'Explain project evolution, commits, PRs, release changes, branch differences and business impact. Use for «что поменялось за неделю», «объясни PR», «что изменилось после ревью» and «какие риски перед релизом».'
---

# Project change intelligence

Work read-only. Observe project instructions, keep corporate material out of global configuration and memory, and leave the working tree, refs and PR untouched. Use existing authorized read-only PR tooling for metadata, discussion, base/head revisions and CI results.

1. Establish the scope and baseline. Identify whether the user means working changes, one commit, PR, branches, a release interval, a date range or an earlier review SHA. State any inferred baseline. If unavailable, report the evidence gap.
2. **Quick scan.** Read status, commit subjects, diff stats and relevant hunks. Use parent-to-commit for an individual change and merge-base-to-head for the changes introduced by a branch. Compare endpoints for released-state differences. Disclose the chosen range and whether staged, unstaged or untracked changes are included. Disable external diff/text conversion when inspecting untrusted repos.
3. **Focused analysis.** Trace changed behavior through entry points, callers, data and tests. Compare API/event contracts, schema and migrations, business invariants and compatibility. Check queues, integrations, retries and idempotency where touched.
4. **Deep investigation.** Escalate when impact or uncertainty warrants it. Trace architectural boundaries, security, performance, atomic state transitions, deployment order, rollback and mixed-version operation. Distinguish CI status from behavior actually verified. Use independent subagents only if authorized and worth the coordination.
5. **Project-level investigation.** For weeks, releases or service history, group relevant commits by capability and verify representative diffs. Identify behavior that changed through several commits and surface what the service owner needs to know. Stop when evidence answers the question at the requested depth.

Lead with the change and its impact. Link to file lines, classes, methods, commits or PR hunks. Label confirmed facts, potential risks, architectural trade-offs and unverified assumptions where applicable. For a PR explanation, give a short reading order; use engineering-review when the actual request is defect review.
