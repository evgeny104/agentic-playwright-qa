# Руководство по Agent Harness

Установка и запуск — в [README.md](README.md). Обязательные правила — в [AGENTS.md](AGENTS.md).

## Структура проекта

```text
pages/                 # Page Objects
tests/                 # UI-тесты и фикстуры
.kimi-code/
  agents/              # роли Kimi Code
  skills/              # навыки и DOM-инвентарь
  hooks/               # установщик, защита файлов и линт
  harness/
    runner/
      cli.py           # команды создания, статуса и продвижения запуска
      workflow.py      # переходы Create Tests, повторы и запуск pytest
    tools/             # launcher, отчётность, схемы JSON и валидаторы
      pipeline.py      # точка входа для существующих команд Runner
    tests/             # регрессии Agent Harness и фикстуры контрактов
    evals/             # эталонные ожидания запусков
  data/
    checklists/        # канонические чек-листы в Git
    runs/              # локальные артефакты Agent Harness
reports/               # результаты и HTML-отчёты pytest
```

## Выбор сценария работы

| Workflow | Задача |
| --- | --- |
| Create Tests | Создать тесты страницы, для которой ещё отсутствует канонический чек-лист |
| Extend Coverage | Добавить сценарии к существующему чек-листу |
| Review Existing | Проверить существующие тесты |
| Fix Failed Tests | Разобрать и исправить падения тестов |

Передайте Kimi URL, тикер, вкладку и ожидаемое поведение. Для ревью или исправления укажите файл теста и приложите лог.

## Create Tests и Quality Gates

```text
Анализ → A → тест-дизайн → B → утверждение чек-листа → автоматизация → C → ревью → D → pytest
```

| Gate | Что проверяет runner |
| --- | --- |
| A | Схему `analysis.json`, run-id и время анализа |
| B | Схему чек-листа, run-id, SHA-256 исходного анализа и ссылки на его сценарии |
| C | Артефакты и границы изменений, Ruff, длину строк и связь чек-листа с собранными тестами |
| D | Схему и run-id отчёта независимого ревью |

Runner связывает утверждение пользователя с SHA-256 чек-листа и проверяет неизменность кандидата после Gate C.
При вердикте `approve` он запускает целевой pytest. Канонический чек-лист сохраняется после успешного прогона.

При сбое на этапе допустим один повтор. Замечания ревью или падение pytest возвращают задачу на автоматизацию
в пределах трёх раундов ревью, включая первый. Итоговый отчёт сохраняется и при остановке по лимиту.

## Возобновление и диагностика запуска

Из корня проекта в активированном окружении:

```powershell
$run = Read-Host 'Run ID'
$runner = '.kimi-code/harness/tools/pipeline.py'
python $runner status --run $run --brief
```

В Create Tests следуйте `next_action`. `agent-start` регистрирует попытку, `advance --brief` принимает результат.
Субагент завершает вызов после передачи результата. На повторный этап Kimi создаёт новый вызов той же роли
и передаёт ему артефакты и замечания.
При сбое вызова передайте в `advance` исход `--agent-outcome timeout` или `--agent-outcome error`.

Если нужно утвердить уже показанный чек-лист на этапе `approval`, используйте SHA-256 из `status`:

```powershell
$approval = Read-Host 'approval_sha256'
python $runner advance --run $run --stage approval --approve $approval --brief
```

Для правок чек-листа используйте `advance --run $run --stage approval --revise --brief`. Повторите Gate B
через `advance` на стадии `design` и согласуйте новую версию.

В прежних workflow используйте отдельные команды `gate`, `promote` и `finish`. Gate C сверяет сводку из
`automation-result.json` с логом pytest. При Extend Coverage добавляйте сценарии к полному каноническому чек-листу.

### Артефакты запуска

ID запуска содержит локальные дату и время: `YYYYMMDD-HHMMSS-<ticker>-<tab>-<rand4>`.

```text
.kimi-code/data/runs/<run-id>/
  run.json             # задача, workflow и цель
  state.json           # стадия, утверждение и попытки Create Tests
  gates.jsonl          # результаты Quality Gates
  timings.jsonl        # этапы, вызовы агентов и инструменты
  run-report.json      # итоговый отчёт
  git-diff.txt         # изменения запуска
  01-analysis/         # analysis.json, analysis.md, dom_inventory.json
  02-design/           # черновик checklist.json и утверждённый approved-checklist.json
  03-automation/       # automation-result.json, логи pytest и результаты Allure
  04-review/           # отчёты round-<N>.json
```

Пробы и их вывод храните в `scratch/` своей фазы. Для разбора падения используйте лог pytest и скриншот Allure.
При диагностическом повторе можно добавить `--tracing=retain-on-failure`.

Runner запрашивает HTML через `--allure-html`. Если Allure CLI собрал отчёт, `status --brief` показывает его путь:

```powershell
$report = python $runner status --run $run --brief | ConvertFrom-Json
allure open $report.pytest.allure_html
```

Если сохранились только сырые результаты:

```powershell
allure serve ".kimi-code/data/runs/$run/$($report.pytest.allure_results)"
```

## Обслуживание хуков

`python .kimi-code/hooks/install.py` из корня проекта обновляет записи текущей копии в
`$KIMI_CODE_HOME/config.toml` или `~/.kimi-code/config.toml`. Скрипт проверяет TOML и сохраняет резервную копию.
Если Kimi доступен в `PATH`, установщик вызывает `kimi doctor config`. Для ручной перезагрузки используйте `/reload`.
Защищённые файлы и охват линта описаны в [AGENTS.md](AGENTS.md).

## Регрессия Agent Harness

После изменений агентов, навыков, хуков или runner выполните регрессии контрактов:

```powershell
python -m pytest -o addopts= .kimi-code/harness/tests/ -v
```

После сквозного запуска сравните артефакты со спецификацией. Например, для исторического TSLA Overview:

```powershell
python .kimi-code/harness/tools/eval_run.py .kimi-code/harness/evals/tsla-overview.json
```

Спецификация задаёт run-id, фазы, пороги pytest и Gates, вердикт ревью.
Для сверки нужны артефакты из `.kimi-code/data/runs/`.

## Тайм-ауты и замеры запусков

Тайм-аут субагента по умолчанию — 10 минут. Его можно изменить через `--timeout-ms 900000` у лаунчера
или `KIMI_SUBAGENT_TIMEOUT_MS`. Флаг `--trace-file` в режиме `-p` измеряет доставку событий CLI.
Фактические длительности этапов и инструментов записываются в `timings.jsonl`.

Входы и результаты ролей описаны в `.kimi-code/agents/`.
При повторе оркестратор передаёт причину и путь к относящейся к ней диагностике.

Для Search готовая браузерная проба собирает подтверждения четырёх сценариев в одном проходе.
Агент проверяет свой артефакт командой `check-artifact`. Она проверяет файл и его структуру,
не меняя состояние запуска. Полную проверку и переход по этапам по-прежнему выполняет Runner.

Сравнивайте прогоны с одинаковой задачей, моделью и моментом остановки. Для Search таким моментом
может быть успешный Gate B перед утверждением чек-листа. Сверьте число сценариев, их содержание,
ссылки на анализ и итог каждого gate.

Если Kimi сохранил записи `usage.record`, отдельно суммируйте вход без кэша, чтение и запись кэша,
выходные токены и число обращений к модели. Считайте каждую запись один раз и исключайте итоговые агрегаты.
Размер контекста в интерфейсе фиксируйте отдельно. Он показывает объём истории, доступной модели на этом шаге.

В цикле Search от создания запуска Runner до записи итогового отчёта Kimi зафиксировал 189 обращений к модели
и 9 351 409 токенов. Из них 8 923 904 прочитаны из кэша, 329 523 составили вход без кэша и 97 982 — выход.
Это замер одного цикла с одобрением ревью и 8 прошедшими тестами. Он не оценивает эффект оптимизации.
