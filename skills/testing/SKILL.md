---
name: testing
description: Use when selecting, writing or safely running automated tests ("покрой тестами", "запусти тесты"), including PHPUnit/Pest, JUnit/Testcontainers, Vitest/Jest and Make-based suites.
---

# Testing

Write meaningful tests, run them only when allowed and safe, report real results. TDD is optional.

For a failing test, use debugging to establish whether the expectation, setup or production behavior is wrong before fixing it. Share test commands and results with verification, which owns the final assessment.

## 1. Project rules first

Check project instructions (`AGENTS.md`, `CLAUDE.md`, `SKILL.md`, docs) for test policy before running anything:

- **Authorization required** ("do not run tests unless the user asks", etc.) → write/update tests, then ask "запустить тесты?"; until the user agrees, report them as not run. Global defaults and short commands like "сделай" are not that authorization; "запусти тесты" is.
- Required commands, wrappers (Sail, docker compose, make) or scenarios → use them.

## 2. Discover commands (prefer the project's own)

Project instructions → `Makefile` → CI config (`.github/workflows`, `.gitlab-ci.yml`, `azure-pipelines.yml`, `Jenkinsfile`) → manifests:

| Stack | Where | Typical focused run |
|---|---|---|
| Laravel / PHP | `composer.json` scripts, `phpunit.xml`, `tests/Pest.php` | `php artisan test --filter=Name`, `vendor/bin/phpunit --filter Name path`, `vendor/bin/pest --filter Name` |
| Gradle (Java/Kotlin/Spring) | `build.gradle(.kts)`, `gradlew` | `./gradlew test --tests 'pkg.ClassTest'` (or `:module:test`) |
| Maven | `pom.xml`, `mvnw` | `./mvnw -q test -Dtest=ClassTest#method` |
| Node / TS | `package.json` scripts, `vitest.config.*`, `jest.config.*` | `npx vitest run path -t name`, `npx jest path -t name` (lockfile's package manager) |
| Go | `go.mod` | `go test ./pkg/... -run TestName` |
| Python | `pyproject.toml`, `pytest.ini`, `tox.ini` | `pytest path -k name` |
| Rust | `Cargo.toml` | `cargo test name` |
| Docker / Make | `docker-compose*.yml`, `Makefile` | the project's target (`make test`, `docker compose run --rm app …`) |

Use the wrapper the project uses (`./gradlew`, `./mvnw`, `sail`, container exec).

## 3. Verify isolation before every first run in a session

Inspect without changing anything and without printing secrets (key names and hosts only; for URLs only the host):

- **Laravel**: `phpunit.xml` `<env>` (`APP_ENV=testing`, `DB_CONNECTION`, `QUEUE_CONNECTION`, `CACHE_*`, `MAIL_MAILER`), the referenced connection in `config/database.php`, and only host keys from `.env.testing` (`grep -E '^(DB_HOST|REDIS_HOST|KAFKA_[A-Z_]*BROKERS?)=' .env.testing`).
- **Spring**: `application-test.*`, `@ActiveProfiles`, Testcontainers vs. fixed URLs.
- **Node/others**: test env files, HTTP mocks (msw, nock), DB/test containers.

Safe: in-memory/sqlite, `localhost`/`127.0.0.1`, docker-compose service names, Testcontainers, fakes (`Http::fake`, `Queue::fake`, WireMock, msw).
Unsafe → do not run, report instead: remote/shared hosts (staging, dev clusters, cloud endpoints), production-like names, real payment/tax/delivery/SMS providers without fakes, shared Kafka/Redis.
Unknown → state what is unknown and ask before running.

## 4. Write tests

1. Read existing tests for the area; copy their style (base class, factories, naming, `RefreshDatabase`, fixtures).
2. Cover success, relevant failure/validation paths, meaningful edge cases, and a regression case for bugs; idempotency/duplicates where retries or money are involved.
3. Assert observable behavior (responses, persisted state, emitted events), not internals.
4. Mock only true boundaries (external HTTP, clock, brokers). Skip trivial getters/framework behavior.

Assert through public interfaces and derive expected values independently from the implementation. Avoid tautological assertions and mocks that merely replay the implementation. Protect business invariants with regression cases using meaningful fixtures. Write tests before or after implementation according to the task and project rules.

## 5. Run and fix

1. Targeted tests first; widen when shared code, contracts or schemas changed.
2. Read the first real error. Decide: test wrong or code wrong relative to intended behavior.
3. Fix failures you introduced; confirm pre-existing failures are unrelated and report separately.
4. Never weaken assertions, add skips, or bend production business logic to satisfy a wrong test.
5. Never change existing test infrastructure (`phpunit.xml`, `.env.testing`, CI files, test profiles, docker-compose) unless the user asks for that change.
6. Coverage only when configured; never invent numbers.

## Report

Commands run with real pass/fail counts, introduced vs. pre-existing failures, isolation verdict, and anything not run with the reason (including "awaiting authorization").
