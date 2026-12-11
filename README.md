# agent-config — персональный Agent Harness

Единый источник правил и навыков для AI-агентов **Claude Code**, **Codex** и **OpenCode** на macOS.
Агент получает общие правила работы из глобального `AGENTS.md`, девять навыков для типовых задач и семь инженерных навыков для конкретного стека или домена. Проектные требования остаются в `AGENTS.md` проекта.

Без TDD-обязаловки, веток, worktree, брейнштормов и согласований на рутину. Коммиты/push — только по явной просьбе.

## Почему правила и skills разделены

| Слой | Где | Когда загружается |
|---|---|---|
| Глобальные правила (стиль работы, git, безопасность, короткие команды) | `AGENTS.md` | всегда, в каждой сессии |
| Skills (процедуры: реализация, тесты, отладка, ревью, discovery, проверка) | `skills/*/SKILL.md` | по описанию задачи или явному вызову |
| Проектные правила (архитектура, бизнес-правила, команды) | `<project>/AGENTS.md` | в этом проекте |
| Проектные skills и документация | `<project>/.agents/skills`, `docs/` | по необходимости |

Обязательное лежит в `AGENTS.md`, потому что автоактивация skills не гарантирована. Skills — детализация, загружаемая только когда нужна (progressive disclosure), поэтому не раздувают контекст.

## Новые возможности

- «Что поменялось за неделю?» и «Объясни PR» загружают `project-change-intelligence` для анализа поведения по Git и PR.
- «Кто вызывает этот метод?» использует `codebase-indexer` в больших репозиториях. Команда `agent-index update --project .` строит или обновляет приватный индекс, а `agent-index find --project . Имя` ищет символы.
- «Проверь UI» загружает `browser-testing` для функциональной проверки в изолированной среде доступным браузерным инструментом.
- Laravel/PHP, Java/Kotlin/Spring, TypeScript, SQL/Redis, Kafka и внешние API получают узкие справочники. Для значимых задач агент выбирает их по стеку модуля, операции и риску. Например, вывод списка курьеров использует обычный REST workflow, а повторный расчёт выплат требует точности, воспроизводимости и аудита.

Установка harness использует Bash 3.2+, Ruby с Psych/YAML и стандартные утилиты macOS. На Linux `make test` тоже проходит (проверено на Ubuntu 24.04, Bash 5.2); там нужен пакет `ruby`. Для индекса нужны Git и Python 3.9+. Пакеты Tree-sitter и браузерные инструменты подключаются отдельно по необходимости. [Использование и ограничения](docs/skills.md) · [Атрибуция upstream](docs/upstream-sources.md)

## Структура

```
~/Documents/
├── agent-config/          # этот репозиторий (можно хранить в приватном GitHub)
│   ├── AGENTS.md          # глобальные правила (канонический источник)
│   ├── skills/            # 16 skills, включая локальный indexer
│   ├── templates/         # AGENTS.md, CLAUDE.md, SKILL.md для новых проектов
│   ├── scripts/           # install, doctor, update, uninstall, init-project, smoke-test (+ lib.sh)
│   └── docs/              # architecture, configuration, skills, migration, troubleshooting, upstream-sources
└── Workspace/             # НЕ git-репозиторий; каждый проект внутри — свой репозиторий
    ├── bellissimo/  personal/  learning/  sandbox/
```

## Установка

```bash
cd ~/Documents/agent-config
make validate          # проверка репозитория
make install DRY_RUN=1 # показать, что будет сделано
make install
make doctor RUNTIME=1  # диагностика + локальная проверка Codex без вызова модели
```

Что делает `install` (подробно — [docs/configuration.md](docs/configuration.md)):

| Агент | Глобальные правила | Skills |
|---|---|---|
| Claude Code | managed-блок с `@~/Documents/agent-config/AGENTS.md` в `~/.claude/CLAUDE.md` | симлинки `~/.claude/skills/<skill>` |
| Codex | managed-блок с **копией** `RTK.md` + файлов из `codex-includes.txt` + `AGENTS.md` в `~/.codex/AGENTS.md` (Codex не поддерживает `@import`) | симлинки `~/.agents/skills/<skill>` |
| OpenCode | симлинк `~/.config/opencode/AGENTS.md` (или managed-блок, если файл уже есть) | читает `~/.agents/skills` и `~/.claude/skills` сам |

Существующие файлы не заменяются: управляемый текст живёт между `<!-- agent-config:begin -->` и `<!-- agent-config:end -->`, перед изменением делается бэкап в `~/.local/state/agent-config/backups/`. Всё созданное записывается в `~/.local/state/agent-config/manifest.tsv`; `uninstall` удаляет только это.

## Ежедневная работа

```bash
cd ~/Documents/Workspace/personal/my-project && codex
cd ~/Documents/Workspace/bellissimo/my-service && claude
```

Пишите коротко: `исправь ошибку в расчёте бонуса`, `покрой тестами CreateOrderUseCase`, `проверь`, `продолжай`, `отчёт`.

После реализации `проверь`, `prover` и `tekshir` означают итоговую проверку diff и безопасные проверки. Без контекста реализации агент проверяет указанный объект или уточняет, о чём речь. `проверь код` и `проверь PR` запускают read-only ревью с замечаниями по файлам и строкам. `проверь UI` задаёт браузерную проверку.

Что происходит на «Исправь ошибку»: агент читает проектный `AGENTS.md` → (debugging) находит ошибку и root cause через `rg`/логи/тест → (implementation) минимальный фикс в стиле проекта → (testing) регрессионный тест, проверка изоляции окружения, запуск релевантных тестов → (verification) `git diff`, линтер/статанализ → короткий отчёт с реальными результатами. Изменения остаются незакоммиченными в текущей ветке.

Таблица коротких команд — в `AGENTS.md`, раздел 9.

## Skills

Автоматически: агент видит `name` + `description` всех skills и подгружает нужный по смыслу запроса.
Явно:

| Агент | Синтаксис |
|---|---|
| Claude Code | `/implementation добавь фильтр по статусу`, `/engineering-review` (до 6 skills подряд в начале сообщения) |
| Codex | `$testing покрой тестами X`, или `/skills` для выбора из списка |
| OpenCode | модель вызывает инструмент `skill`; пользователь — «use the testing skill …» (не проверено: OpenCode не установлен) |

Ограничения автоактивации: срабатывание зависит от модели и формулировки описания, не гарантировано. Поэтому всё критичное продублировано правилами в `AGENTS.md`, а skills — только процедуры. Подробнее: [docs/skills.md](docs/skills.md).

**Имена skills** не пересекаются со встроенными командами Claude Code (`/code-review`, `/debug`, `/verify` …) и системными skills Codex — это проверяет `make doctor`. Ревью: `/engineering-review` (наш skill) или встроенный `/code-review` Claude Code.

## Приоритет инструкций

1. Политики организации / managed settings — всегда выше.
2. Проектные `AGENTS.md` / `CLAUDE.md` / проектные skills — архитектура, бизнес-правила, ограничения.
3. Глобальный `AGENTS.md` — стиль работы и безопасные defaults.
4. Общие best practices.

Специфика агентов (проверено по документации): Codex склеивает глобальный и проектные `AGENTS.md` от корня репозитория к текущей папке, более близкие файлы идут позже и имеют приоритет; Claude Code загружает `~/.claude/CLAUDE.md` + проектный `CLAUDE.md` (а `AGENTS.md` — только если `CLAUDE.md` нет, иначе через `@AGENTS.md`); OpenCode загружает глобальный файл и все `AGENTS.md` от текущей папки вверх (в папке без `AGENTS.md` — `CLAUDE.md`). Детали — [docs/configuration.md](docs/configuration.md).

## Проекты

Новый проект или проект без инструкций:

```bash
make init-project PROJECT=~/Documents/Workspace/personal/my-project DRY_RUN=1
make init-project PROJECT=~/Documents/Workspace/personal/my-project
```

Создаёт `AGENTS.md` из шаблона (стек и команды определяются автоматически) и `CLAUDE.md` с `@AGENTS.md`. Существующие файлы никогда не перезаписываются; git не инициализируется. Затем попросите агента: «используй project-discovery и заполни TODO в AGENTS.md».

Глобальное окружение только дополняет проекты: проектные `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, локальные skills, документация, тестовая и git-конфигурация не изменяются ни скриптами, ни агентом без явной просьбы. `init-project` — только для проектов без инструкций и только по явному запуску. Существующие `AGENTS.md`/`CLAUDE.md` с правилами вроде «не запускать тесты без разрешения» и «спрашивать про ветку» продолжают действовать, пока вы их явно не мигрируете. См. [docs/migration.md](docs/migration.md).

## Новый skill

1. `cp -R templates/SKILL.md skills/<name>/SKILL.md` (каталог = `name`, `[a-z0-9-]`, ≤ 64 символа).
2. Однострочный `description` с ситуациями и фразами-триггерами.
3. `make validate && make update`.

## Обслуживание

```bash
make update            # переподключить skills (новые/переименованные), обновить копию для Codex, doctor
make doctor            # статическая проверка; RUNTIME=1 — плюс 'codex debug prompt-input' (локально, без модели)
make uninstall DRY_RUN=1 && make uninstall   # снять только управляемые ресурсы
make test              # e2e smoke-тест в изолированном фейковом HOME
make test-full         # тесты индексатора со всеми парсерами (установить зависимости заранее)
```

Сценарии для сравнения Codex и Claude Code с инженерными навыками и без них описаны в [evals](evals/README.md). Обычный `make test` проверяет runner с подставными CLI без запросов к модели.

После правки `AGENTS.md`, `~/.codex/RTK.md`, `codex-includes.txt` или файлов из него обязательно `make update`: Claude и OpenCode читают файл напрямую, а Codex — копию.

## Перенос на другой компьютер

```bash
git clone <private-repo> ~/Documents/agent-config
cd ~/Documents/agent-config && make install && make doctor RUNTIME=1
```

Секретов, сессий и проектного кода в репозитории нет — переносить больше нечего.
Инициализация репозитория (если ещё не сделано): `git init && git add -A && git commit -m "agent-config"` — вручную, скрипты этого не делают.

## Документация

- [docs/architecture.md](docs/architecture.md) — модель слоёв и управляемые ресурсы
- [docs/configuration.md](docs/configuration.md) — пути и приоритеты по агентам
- [docs/skills.md](docs/skills.md) — skills, активация, авторинг
- [docs/migration.md](docs/migration.md) — миграция существующих проектных инструкций
- [docs/troubleshooting.md](docs/troubleshooting.md) — диагностика
