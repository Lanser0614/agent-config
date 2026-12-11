---
name: debugging
description: Use when investigating a symptom, error, failing test, request, job or regression and fixing its root cause ("исправь ошибку", "исправь тесты", "почему падает", "isprav", "tuzat").
---

# Debugging

Find the real cause with evidence, fix it narrowly, prove it is fixed.

## Workflow

1. Read the exact error message, exception class, and the first frames that belong to project code.
2. Locate that code and the data/inputs that reach it.
3. State the expected behavior (from tests, docs, callers or the user).
4. Form the most likely hypothesis; check it against code, git history (`git log -L`, `git blame` on the lines) and filtered logs.
5. Reproduce when possible: a focused test, a command, or a minimal request in a safe environment.
6. Confirm the cause with evidence before changing code.
7. Apply a focused fix at the root cause.
8. Add a regression test when the failure can recur.
9. Re-run the reproduction and relevant tests when allowed and isolated. Use testing for suite selection or setup and verification for the final diff and check results.

## Rules

- Fix causes, not symptoms: no blanket `try/catch`, null-guards or retries that hide the defect.
- No random speculative edits; each change must follow from evidence.
- Change strategy after a failed attempt instead of repeating it.
- Filter logs (`rg`, `tail -n`, `jq` selectors, time windows); never dump them whole.
- Keep existing error handling, logging and alerting intact.
- Debug against local/test environments only; never production data or integrations.
- If the cause cannot be confirmed, say so, list the evidence and the remaining hypotheses.
