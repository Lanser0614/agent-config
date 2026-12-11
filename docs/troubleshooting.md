# Troubleshooting

## Навык виден, но не выбран

Сверьте стек и затронутую операцию с [таблицей маршрутов](../skills/project-discovery/references/context-selection.md). Навык может быть лишним для конкретного изменения, даже если технология есть в зависимостях проекта. Для проверки вызовите нужный skill явно в свежей сессии. При выборе лишнего паттерна покажите агенту локальные инструкции и конкретную границу изменения. Если проверка относится к безопасности, финансам или архитектуре, укажите соответствующий инвариант.

Если справочник недоступен, проверьте валидность ссылок через `make validate` и подключение каталога через `make doctor`. Как провести поведенческую проверку, описано в [сценариях](skills.md#сценарии-выбора-и-оценки).

Начинайте с `make doctor RUNTIME=1`. Метки: `[static]` — проверены файлы/ссылки; `[runtime]` — подтверждено самим агентом.

| Симптом | Причина / решение |
|---|---|
| `[WARN] ... foreign symlink` / `exists and is not managed` | В целевом месте уже есть чужой skill с тем же именем. Ничего не перезаписано. Переименуйте/удалите чужой вручную, затем `make install`. |
| `[FAIL] broken symlink` | Репозиторий перемещён или skill удалён. `make update` удалит устаревшие управляемые ссылки; чужие — вручную. |
| `codex: managed block ... is stale` | Изменён `AGENTS.md`, `~/.codex/RTK.md` (например, после `rtk init --codex`) или файл из `codex-includes.txt`. `make update`. |
| `codex: AGENTS.override.md shadows AGENTS.md` | Codex читает только override. Перенесите его содержимое в `~/.codex/AGENTS.md` и удалите override. |
| `codex: '@…' is not resolved by Codex` | Codex не разворачивает `@import`; строка уходит в контекст как текст. `~/.codex/RTK.md` встраивается автоматически (managed block); для других файлов добавьте путь в `codex-includes.txt` и выполните `make update`. |
| `name conflict: skill 'X' collides with ...` | Имя skill совпадает со встроенной командой Claude Code или системным skill Codex и молча заменит его. Переименуйте каталог и `name`, затем `make update`. |
| Claude не видит правила | В сессии: `/memory` — должен быть `~/.claude/CLAUDE.md` с импортом `agent-config/AGENTS.md`. Проверьте, что строка `@~/…` не внутри code block. |
| Claude не видит skill | `/skills`; убедитесь, что `~/.claude/skills/<name>` → репозиторий и frontmatter валиден (`make validate`). |
| Проект игнорирует `AGENTS.md` в Claude | Есть `CLAUDE.md` без `@AGENTS.md`. Добавьте импорт. |
| Агент не запускает тесты / спрашивает про ветку | Действуют проектные правила (не мигрировано). См. docs/migration.md. |
| `make install` выдаёт `error: fix invalid skills` | `make validate` покажет причину (name ≠ каталог, многострочный description и т. п.). |

Откат: `make uninstall` (только управляемое), бэкапы оригиналов — `~/.local/state/agent-config/backups/`.
