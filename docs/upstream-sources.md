# Источники адаптации

Upstream — [larchanka/skills](https://github.com/larchanka/skills), ревизия [0e0cfbeb87ae510c452da35b3e91bce0e63bbb05](https://github.com/larchanka/skills/commit/0e0cfbeb87ae510c452da35b3e91bce0e63bbb05). Оригинальная [лицензия MIT и copyright notice](licenses/larchanka-skills-MIT.txt).

| Исходники upstream | Адаптация в harness |
|---|---|
| `project-change-intelligence/SKILL.md` | Глубина расследования по масштабу, согласование baseline, отчёт с доказательствами. Убраны постоянные записи истории, сохранение checkpoint и обязательная координация. |
| `codebase-context-generator/{SKILL.md,README.md}`, `scripts/{common,ast_scanner,dependency_graph,symbol_graph}.py` внутри этого skill | Использованы идеи загрузки грамматик Tree-sitter, AST-извлечения, графов импортов и вызовов, выгрузки сигнатур. Реализация CLI, формат, фильтры, синхронизация и тесты написаны для harness. |
| `codebase-context-generator/tests/test_{ast_scanner,dependency_graph,symbol_graph}.py` | Использованы как ориентир для проверок символов, импортов и навигации. Добавлены CLI fixture-тесты изоляции, обновления и конкурентности. |
| `manual-automation/SKILL.md` | Последовательность от readiness до проверки сценария, console/network и cleanup. Убраны фиксированный порт, остановка чужих процессов и установка Chrome DevTools MCP. |
| `code-review/SKILL.md` | Пять осей, глубина по риску, конкретные причины замечаний. Исключены лимит строк, обязательные гейты и отдельный дублирующий skill. |
| `test-driven-development/SKILL.md` | Проверки поведения через публичные интерфейсы и независимые ожидаемые значения. Исключены обязательные red/green, согласования и связка с refactoring. |
| `refactoring/SKILL.md` | Удаление сложности, прямой код, канонические помощники, атомарность и идемпотентность. Исключены обязательные CRAP, jscpd, mutation testing и разбиение по размеру. |
| `requirements.txt`, `codebase-context-generator/scripts/verify_context.py` | Исходный набор пакетов и верификатор проектной документации не переносятся. Свой узкий список грамматик в `skills/codebase-indexer/requirements.txt`, тесты на stdlib. |

В `docs/licenses/` лежит оригинальная лицензия. Остальные файлы содержат собственные адаптации. Upstream автоматически не обновляется. Workflow генерации `AGENTS.md`, `context/`, `.context_cache/`, другие upstream skills, публикация и оркестрация не устанавливаются.
