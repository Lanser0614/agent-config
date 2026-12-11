# Архитектура

## Слои инструкций

```
Org / managed policy          (вне этого репозитория, всегда приоритетнее)
  └─ Global AGENTS.md         (agent-config/AGENTS.md — как работать со мной)
       └─ Global skills       (agent-config/skills — процедуры, по требованию)
            └─ Project AGENTS.md   (архитектура, бизнес-правила, команды, ограничения)
                 └─ Project skills (.agents/skills, .claude/skills — специфичные процедуры)
                      └─ Project docs (docs/, ADR, TDD — загружаются по ссылке)
                           └─ Local code patterns (фактический стиль кода)
```

Принципы:

- Обязательное — только в `AGENTS.md` (глобальном или проектном). Skills не несут обязательных правил, которые нигде больше не записаны.
- Нет дублирования: глобальные правила не копируются в проекты, проектные — не поднимаются в глобальные.
- Progressive disclosure: агент видит только имя/описание skill, тело загружается при необходимости.
- Глобальные правила не отменяют проектных ограничений; при конфликте агент следует проекту и сообщает о конфликте.

## Управляемые ресурсы

| Ресурс | Тип | Владение |
|---|---|---|
| `~/.claude/skills/<skill>` | симлинк → `agent-config/skills/<skill>` | manifest |
| `~/.agents/skills/<skill>` | симлинк → `agent-config/skills/<skill>` | manifest |
| `~/.local/bin/agent-index` | симлинк → CLI внутри skill | manifest |
| `~/.claude/CLAUDE.md` | managed-блок (`@import`) | manifest, `existing`/`created` |
| `~/.codex/AGENTS.md` | managed-блок (копия AGENTS.md) | manifest |
| `~/.config/opencode/AGENTS.md` | симлинк или managed-блок | manifest (только если OpenCode установлен) |

Состояние: `~/.local/state/agent-config/manifest.tsv` (`kind<TAB>path<TAB>extra`), бэкапы — `~/.local/state/agent-config/backups/<timestamp>/<original-path>`.

Правила владения:

- Симлинк считается нашим, только если записан в manifest и указывает туда же, куда записано. Чужие файлы/ссылки не трогаются (warning).
- Блок удаляется только между маркерами; файл удаляется, только если его создал installer и он стал пустым.
- Перед любым изменением существующего файла — бэкап; запись через `cat >` сохраняет inode и права (например, `600`).

## Почему так

- Симлинки по одному skill, а не замена каталога `skills/`: в `~/.agents/skills` и `~/.claude/skills` уже есть сторонние skills (`find-skills`, `grilling`, …).
- `@import` для Claude, копия для Codex: Codex 0.169 передаёт строки `@path` как обычный текст (проверено через `codex debug prompt-input`).
- Установщик использует Bash 3.2, Ruby/Psych и стандартные утилиты macOS. Индексатор выполняется по запросу через Python, хранит снимки отдельно от установочного manifest и не требует демона.
