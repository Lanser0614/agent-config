---
name: verification
description: Use before declaring a development task complete, when asked to verify or validate changes, or to produce a final report of what was changed and checked ("проверь всё", "отчёт", "otchet", "готово?").
---

# Verification

Confirm with evidence that the work is complete and nothing else changed.

## Workflow

1. `git status` and `git diff` (plus `--staged`) for the touched files.
2. Confirm every requested behavior is implemented; map each requirement to code.
3. Look for accidental changes: debug output, unrelated formatting, stray files, removed code, secrets.
4. Run targeted tests for the change.
5. Run broader tests when shared code, contracts or data models changed.
6. Run the project's formatter/linter in check mode on touched files when available.
7. Run static analysis (PHPStan/Larastan, ktlint/detekt, ESLint, `tsc --noEmit`, etc.) if configured.
8. Run build or type checks when relevant to the change.
9. Run coverage only if the project uses it and the change warrants it.
10. Check the project's documentation requirements (docs, ADR, CHANGELOG) are met.
11. Report.

For web UI changes, use browser-testing when a browser scenario provides useful evidence and the environment is safe and authorized. Keep backend verification focused unless the change has browser-visible effects.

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
