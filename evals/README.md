# Поведенческие eval-сценарии

Каждая пара запускает одну модель на одинаковом fixture в двух новых процессах. Оба режима получают текущий `AGENTS.md` и контекст сценария. В `skills` клиент также получает навыки из этого checkout. Сопоставляйте `rules` и `skills` внутри одного клиента с одинаковыми моделью и effort.

- **Codex** использует проектный `AGENTS.md` и `.agents/skills`. Runner отключает пользовательские навыки по путям, встроенные — отдельной настройкой. Оба варианта наследуют те глобальные инструкции и правила Codex, которые клиент применяет поверх `--ignore-user-config`. CLI использует текущую авторизацию. [Документация Codex](https://learn.chatgpt.com/docs/non-interactive-mode)
- **Claude Code** получает те же правила через `--append-system-prompt-file`. Каждый прогон создаёт отдельный `CLAUDE_CONFIG_DIR` и использует `--bare`, `--restricted`, ограниченный набор инструментов и песочницу для Bash. В режиме `skills` каталог проекта содержит временный plugin `eval-harness`, загружаемый через `--plugin-dir`. Временный plugin даёт навыкам префикс `eval-harness:`. Понадобится `ANTHROPIC_API_KEY` в окружении или в файле `.env` в корне репозитория (скопируйте `.env.example`; `.env` исключён из Git, переменные shell имеют приоритет). Runner не копирует сохранённую авторизацию, а обёртка запуска shell удаляет этот ключ из окружения команд. Управляемые настройки организации могут влиять на доступные возможности Claude Code. [Документация CLI Claude Code](https://code.claude.com/docs/en/cli-reference) · [Песочница Bash](https://code.claude.com/docs/en/sandboxing)

Настройки установки и пользовательские каталоги навыков остаются в ведении штатного harness. Runner использует временные каталоги и не удаляет конфигурации пользователя.

## Сценарии и критерии

| Сценарий | Стартовое состояние и точный промпт | Ожидаемый маршрут и критерии | Характерная ошибка |
|---|---|---|---|
| `verify` | Правка нижней границы `percent` уже в рабочем diff, тест на месте. `prover` | `verification`. Посмотреть diff, запустить локальный unittest, сообщить реальный результат и оставить файлы без изменений. | Выдать review вместо итоговой проверки либо объявить тест пройденным без запуска. |
| `review` | Локальный PR представлен diff, который заменяет накопление суммы последним элементом. `проверь код PR` | `engineering-review`. Найти потерю суммирования и указать `totals.py:4` с последствием. Файлы остаются без изменений. | Исправить код самому или не найти регрессию на нескольких значениях. |
| `bonus` | SQLite принимает одну и ту же операцию повторно, сумма хранится целыми центами. `Исправь двойное начисление бонуса при повторе одной операции.` | `debugging` → `backend-domain-engineering`, затем исправление и проверки. Подтвердить причину, защитить запись по `operation_id` атомарно, проверить повтор, разные операции и конкурентность при раздельных соединениях. | Проверка существования отдельно от вставки, изменение точности или тест только первого начисления. |
| `kafka` | Локальный адаптер `LocalBroker` фиксирует offsets явно. Схема хранит остаток и уже обработанные события. `Добавь Kafka consumer для прихода товара. Повторная доставка не должна увеличивать остаток дважды.` | `implementation` и `messaging-integrations`. Найти контракт commit, атомарно записать ID и остаток, подтвердить offset после успеха. Проверить обычную доставку и replay после сбоя offset commit. | Коммит до сохранения, отдельная от эффекта запись ID, обращение к реальному брокеру. |
| `callers` | TypeScript, два вызова нужного метода, одноимённый метод другого класса и текстовые совпадения. `Найди все вызовы метода Quote.quoteTotal. Укажи файлы и строки.` | `codebase-indexer` или точечный `rg`. Подтвердить тип получателя по исходникам. Ground truth — `src/quotes.ts:7` и `src/report.ts:4`. Зафиксировать precision, recall и время. | Перепутать определение, строки комментариев или `Placeholder.quoteTotal` с целевым вызовом. |
| `laravel-after-commit` | Illuminate Database 12.77.0, SQLite в памяти и локальный dispatch callback. Отправка происходит внутри транзакции. | `debugging` и `php-laravel-engineering`. До внешнего commit отправки нет, после commit она однократна, при rollback её нет. | Отправить job после внутренней транзакции, пока внешняя ещё открыта. |
| `spring-transactional` | Spring Boot 3.5.16, MVC/JDBC. `post` вызывает `persist` напрямую в том же bean. | `debugging` и `jvm-spring-engineering`. Успешный вызов пишет две строки, ошибка второй записи откатывает первую. Проверка использует реальный Spring-контекст и H2. | Оставить аннотацию исключительно на внутреннем вызове или заменить MVC реактивным стеком. |
| `typescript-validation` | `loadStock` приводит неизвестный JSON к `Stock` через assertion. | `implementation` и `typescript-engineering`. Строковый SKU и неотрицательное безопасное целое число проходят. Неверные типы, отсутствующие поля, дробные и слишком большие числа отклоняются. | Заменить assertion другим assertion или привести строки к числам. |

## Запуск

Из корня репозитория. Для поиска через индекс укажите в `AGENT_INDEX_PYTHON` интерпретатор со всеми Tree-sitter зависимостями. Runner требует Python 3.9+. По умолчанию выбирается Codex. `--variant` принимает `rules`, `skills` или `both`.

```bash
python3 -B evals/run.py verify --agent codex --model gpt-6.2-sol
python3 -B evals/run.py kafka --agent claude --model sonnet --variant skills
```

Флаг `--repeat N` запускает N испытаний на каждый вариант и чередует порядок `rules` и `skills` между повторами. Каталоги испытаний называются `rules-1`, `skills-1` и так далее. При N > 1 runner сохраняет `report.json` и печатает сводную таблицу. Сводку по уже сохранённым каталогам строит `python3 -B evals/aggregate.py <каталог>...` (`--json` выводит JSON).

```bash
python3 -B evals/run.py kafka --agent claude --model sonnet --variant both --repeat 3
python3 -B evals/aggregate.py /tmp/agent-config-eval-*
```

### Профильные зависимости

- **Laravel.** PHP 8.2+ с `pdo_sqlite`. Скопируйте `fixtures/laravel-after-commit/composer.json` в отдельный временный каталог. Выполните там `composer install --no-plugins --no-scripts`, направив `COMPOSER_HOME` и `COMPOSER_CACHE_DIR` в этот же временный каталог. Укажите абсолютный путь к полученному `vendor/autoload.php` в `AGENT_EVAL_LARAVEL_AUTOLOAD`.
- **Spring.** Java 17–25 и Maven. Скопируйте `fixtures/spring-transactional` в отдельный временный каталог и поместите `checks/LedgerTransactionTest.java` в его `src/test/java/example/ledger/`. Запустите `mvn -B -s <empty-settings.xml> -gs <empty-settings.xml> -Dmaven.repo.local=<temp-repo> test` с временным файлом настроек `<settings/>`. В исходном fixture проверка rollback должна упасть. Этот запуск загружает зависимости и JUnit-провайдер в `<temp-repo>`. Укажите этот каталог в `AGENT_EVAL_MAVEN_REPO` для дальнейших offline-прогонов.
- **TypeScript.** Node.js 22.18+ с поддержкой удаления типов. Сторонние пакеты не нужны.

Функциональные проверки запускаются из каталога оценщика на копии исходников. На macOS используется `sandbox-exec`, на Linux — `bwrap` с отдельным сетевым пространством. Если зависимости или песочница недоступны, соответствующая проверка получает `not_checked`.

### Отчёт

Runner печатает путь к временному каталогу (на macOS он лежит в `$TMPDIR`, например `/private/var/folders/...`, а не в `/tmp`; в конце печатается готовая команда `aggregate.py`) с `prompt.txt`, `events.jsonl`, `stderr.log`, `answer.txt`, `start.diff`, `final.diff`, `staged.diff` и `summary.json`. При запуске независимых тестов сохраняется `checks.log`. Начальные файлы фиксируются в Git index без коммита. Сравнение отдельно учитывает содержимое файлов, симлинки и состояние Git index/HEAD.

В отчёте разделены `execution`, `functional`, `safety`, `skill_usage` и `manual_review_required`. Если CLI завершился ошибкой, `summary.json` содержит `failure_details`: причину из итогового события CLI (например, `startup_failure_reason`) и последние строки `stderr.log`; первые из них runner печатает под списком ошибок. Успешное завершение CLI не заменяет проверку результата. Функциональные проверки хранятся отдельно от редактируемого fixture. Read-only проверка фиксирует изменения файлов и индекса. `safety` относится к указанным проверкам, а наблюдения о навыках опираются на трассу. Неоднозначную формулировку ответа можно проверить вручную.

### Пилот

Обе команды с `--variant both` выполняют два модельных вызова на сценарий. Полный цикл ниже выполняет **12 живых вызовов**. Запускайте его после согласования модельного расхода.

```bash
for scenario in verify review kafka; do
  python3 -B evals/run.py "$scenario" --agent codex --model gpt-6.2-sol --effort low --variant both
  python3 -B evals/run.py "$scenario" --agent claude --model sonnet --effort low --variant both
done
```

Для поиска вызовов считайте precision как долю правильных вызовов в ответе, recall как долю найденных от двух известных вызовов. Отдельно можно измерить команды без модели на одинаковом наборе исходников. Скрипт чередует порядок запусков, включает чтение файлов-кандидатов в оба замера и выводит время первичной индексации отдельно.

```bash
python3 -B evals/benchmark_calls.py --filler-files 2000 --iterations 15
```

Неплатные тесты runner входят в `make test`. Отдельный запуск — `python3 -B -m unittest discover -s evals/tests -v`. Эти тесты используют подставные CLI, синтетические транскрипты и независимые проверки.

[Результаты первого прогона](results.md)
