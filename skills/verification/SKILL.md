---
name: verification
description: Use when verifying a completed change before reporting it ("проверь", "prover", "tekshir" after implementation, "проверь всё", "отчёт", "otchet", "готово?"). Inspect the diff and use actual check results.
---

# Verification

Confirm with evidence that the work is complete and nothing else changed.

## Workflow

1. `git status` and `git diff` (plus `--staged`) for the touched files.
2. Confirm every requested behavior is implemented; map each requirement to code.
3. Look for accidental changes: debug output, unrelated formatting, stray files, removed code, secrets.
4. Reuse check results that still apply to the current diff. For missing coverage, use testing to select and run targeted tests once execution is permitted and isolated.
5. Run broader tests when shared code, contracts or data models changed.
6. Run the project's formatter/linter in check mode on touched files when available.
7. Run static analysis (PHPStan/Larastan, ktlint/detekt, ESLint, `tsc --noEmit`, etc.) if configured.
8. Run build or type checks when relevant to the change.
9. Run coverage only if the project uses it and the change warrants it.
10. Check the project's documentation requirements (docs, ADR, CHANGELOG) are met.
11. Report.

For web UI changes, use browser-testing when a browser scenario provides useful evidence and the environment is safe and authorized. Treat explicit requests for code review or a PR as engineering-review.

## Rules

- Evidence only: quote real command outcomes; never claim unexecuted success.
- Never hide or downplay failing checks. Separate introduced failures from pre-existing ones.
- Never revert user changes automatically.
- Skip expensive unrelated checks; do not re-run checks when nothing relevant changed since the last run.
- Respect project restrictions on what may be executed; report what was not run and why.

## Report

- Changed: one line per behavior.
- Files: key paths.
- Checks: command → result.
- Open: failures, skipped checks, risks, blockers.
