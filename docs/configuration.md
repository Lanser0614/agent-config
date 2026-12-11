# Конфигурация агентов

Проверено 2026-12-09 на Claude Code 2.1.339 и Codex 0.169.0; OpenCode не установлен — по документации.

## Claude Code

Источник: https://code.claude.com/docs/en/memory, https://code.claude.com/docs/en/skills

- Пользовательские инструкции: `~/.claude/CLAUDE.md`. Поддерживает `@path` импорты (относительные, абсолютные, `~/…`), глубина до 4. Импорты в code span/code block игнорируются.
- Установка добавляет managed-блок со строкой `@~/Documents/agent-config/AGENTS.md`. HTML-комментарии маркеров вырезаются перед подачей в контекст.
- Проектные: `CLAUDE.md` в текущей папке и выше — при запуске; в подпапках — по требованию. `AGENTS.md` читается нативно (с 2.1.277) **только если нет `CLAUDE.md`** (настройка `/config` → Project instructions). Поэтому в проектах используем `CLAUDE.md` = `@AGENTS.md`.
- Skills: `~/.claude/skills/<name>/SKILL.md`; симлинк каталога поддерживается. Приоритет: enterprise > personal > project; плагины в своём namespace.
- Личный skill с именем встроенного skill заменяет его (кроме зарезервированных `ship`, `ship-local`, `steward`); алиасы встроенного продолжают работать. Поэтому наш ревью-skill называется `engineering-review`; doctor проверяет пересечения.
- Явный вызов: `/skill-name аргументы` в начале сообщения. Проверка: `/skills`, `/memory`, `/doctor` внутри сессии.
- Организационные политики (managed settings, org instructions) применяются поверх и имеют приоритет.

## Codex

Источник: https://learn.chatgpt.com/docs/agent-configuration/agents-md, https://learn.chatgpt.com/docs/build-skills

- Глобальные: `$CODEX_HOME` (по умолчанию `~/.codex`): первый непустой из `AGENTS.override.md`, `AGENTS.md`. Наличие `AGENTS.override.md` полностью скрывает `AGENTS.md` — doctor это проверяет.
- `@import` **не поддерживается**: строка передаётся как текст. Поэтому `install` кладёт в один managed-блок `~/.codex/RTK.md` (без маркера `rtk-owned`) и копию глобальных правил; `make update` обновляет, `doctor` падает, если копия устарела. Пользовательская строка `@…/RTK.md` остаётся как есть (безвредный текст). Другой путь к RTK: `AGENT_CONFIG_RTK_MD=/path make update`.
- Другие файлы, которые Codex должен видеть (то, что в Claude подключается через `@path`), перечислите в `codex-includes.txt` в корне репозитория: по одному пути на строку, абсолютный или `~/…`, `#` для комментариев. `make update` встраивает их в тот же managed-блок после RTK.md, дубликаты и отсутствующие файлы пропускаются, `doctor` падает при устаревшей копии или относительном пути. Другой список: `AGENT_CONFIG_CODEX_INCLUDES=/path/list.txt`.
- Проектные: от корня git к текущей папке, в каждой папке один файл (`AGENTS.override.md` → `AGENTS.md` → fallback-имена). Склейка сверху вниз; ближние файлы идут позже и имеют приоритет. Лимит `project_doc_max_bytes` = 32 KiB на сумму.
- Skills: пользовательские — `~/.agents/skills` (симлинки поддерживаются); проектные — `.agents/skills` от cwd до корня репо. Дубликаты имён не сливаются — оба видны в списке.
- Явный вызов: `$skill-name`, или `/skills`.
- Runtime-проверка без вызова модели: `codex debug prompt-input "x"` печатает JSON с итоговым контекстом (используется в `make doctor RUNTIME=1`).

## OpenCode

Источник: https://opencode.ai/docs/rules/, https://opencode.ai/docs/skills/

- Глобальные: `~/.config/opencode/AGENTS.md`; если его нет — `~/.claude/CLAUDE.md`. После установки agent-config для OpenCode fallback на `~/.claude/CLAUDE.md` перестаёт работать (это нормально: глобальные правила те же).
- Проектные: все `AGENTS.md` от текущей папки вверх (в папке без `AGENTS.md` — `CLAUDE.md`). Конфликты не разрешает.
- `@import` в rules не документирован, поэтому для существующего файла используется копия-блок, для отсутствующего — симлинк.
- Skills: `~/.config/opencode/skills`, совместимость `~/.claude/skills`, `~/.agents/skills`; одинаковый ID — побеждает источник, зарегистрированный позже. Наши skills видны через оба каталога, указывают на один источник — дублирования содержимого нет. В `~/.config/opencode/skills` ничего не ставим.
- Вызов: модель — инструмент `skill`; пользователь — просьба «use the X skill».
- `install` настраивает OpenCode только если команда `opencode` найдена. После установки OpenCode: `make update`.

## Исходная установка до расширения harness

| Агент | Версия | Глобальные правила | Skills |
|---|---|---|---|
| Claude Code | 2.1.339 | `~/.claude/CLAUDE.md` (блок `@import`) | `~/.claude/skills/<6 skills>` |
| Codex | 0.169.0 | `~/.codex/AGENTS.md` (блок-копия) | `~/.agents/skills/<6 skills>` |
| OpenCode | не установлен | — | (увидит `~/.agents/skills` и `~/.claude/skills`) |

Не изменялось: `settings.json`, `config.toml`, хуки (claude-mem, rtk), модели, sandbox/permissions, авторизация, плагины.

`make update` регистрирует все валидные каталоги skills и управляемый CLI `~/.local/bin/agent-index` в manifest. Для записи нужны разрешения на каталоги глобальной конфигурации и состояния.

Новые инженерные навыки подключаются теми же симлинками. Держите справочники внутри каталогов skills. В `codex-includes.txt` имеет смысл указывать только текст, который действительно должен входить в глобальный контекст каждой сессии.

`make doctor` проверяет файлы и ссылки. `make doctor RUNTIME=1` дополнительно проверяет вывод локального Codex CLI, если интроспекция доступна. В Claude Code проверьте список навыков и загруженные инструкции через `/skills` и `/memory`. Список команд можно независимо проверить на этапе инициализации Agent SDK. В OpenCode откройте локальную сессию и проверьте доступный список инструмента `skill`, включая фильтры `permission.skill`. Результаты CLI относятся к терминальной сессии. Codex Desktop и другие поверхности могут использовать другой контекст.
