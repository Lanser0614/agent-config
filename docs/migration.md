# Миграция существующих проектных инструкций

Глобальная установка **не меняет** проектные файлы. Пока проект не мигрирован, его ограничения действуют (например, «не запускать тесты без разрешения» побеждает глобальное «запускать тесты автоматически»), а агент сообщает о конфликте.

Детальные отчёты и предлагаемые файлы по конкретным рабочим проектам хранятся вне этого репозитория (он не должен содержать корпоративных данных): `~/Documents/Workspace/sandbox/agent-config-migration/<project>/`.

## Процесс

1. Инвентаризация: `AGENTS.md`, `CLAUDE.md`, корневой `SKILL.md`, `.claude/`, `.agents/skills`, docs/ADR/шаблоны.
2. Классификация каждого правила:
   - **универсальное** (токены, контекст, коммуникация, общие правила реализации/отладки/тестирования, git) → уже есть в глобальном `AGENTS.md` или skills → удалить из проекта;
   - **проектное** (версии, архитектура, модули, неймспейсы, паттерны, БД, финансы, очереди/интеграции, документация, DoD) → оставить в проектном `AGENTS.md`;
   - **устаревшее ограничение workflow** → заменить (см. ниже) только с вашего согласия.
3. `AGENTS.md` проекта — канонический; `CLAUDE.md` → `@AGENTS.md` (+ только Claude-специфика).
4. Подробные контракты (например, корневой `SKILL.md` с правилами Laravel) — оставить файлом и сослаться из `AGENTS.md` («прочитай перед нетривиальным изменением»), а не копировать.
5. Применить, просмотреть `git diff`, закоммитить самостоятельно.

## Замены для устаревших ограничений

| Было | Предлагается |
|---|---|
| Before starting a new task that changes files, ask the user whether to create a new branch… Wait for their answer… | Work on the current branch. Create a branch only when asked; name it `feature/{number}-{short-description}`. |
| Do not run tests unless the user explicitly asks… | Run relevant tests automatically after changes, only after verifying the test environment is isolated (see Tests → Isolation). Never against shared/production DB, Redis, Kafka or external integrations. |
| A request to implement, fix, or validate a change does not by itself authorize commits or test execution. | A request to implement, fix or validate authorizes local edits and safe test execution; it does not authorize commits, pushes or branch changes. |
| Leave tests unexecuted until the user explicitly authorizes running them | Удалить. |
| Do not create commits unless the user explicitly asks | Сохранить (совпадает с глобальным; можно удалить как дубль). |

Обязательно оставить в проекте: явный раздел **Tests → Isolation** с фактами (какая БД, очередь, кэш, моки интеграций), чтобы агент мог проверить безопасность автоматического запуска.

## Шаблон отчёта по проекту

- Сохраняется (проектное)
- Перенесено в глобальный AGENTS.md
- Перенесено в skills
- Предлагается изменить
- Дубликаты
- Конфликты
- Устаревшее
- Проектные ограничения
- Недостающая информация
- Риски миграции
