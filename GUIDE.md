# Руководство по Agent Harness

Начальная настройка описана в [README.md](README.md). Обязательные правила проекта собраны в [AGENTS.md](AGENTS.md).

## Структура проекта

```text
pages/                # Page Objects (Search, AAPL, NVDA, TSLA)
tests/                # UI-тесты и фикстуры
conftest.py            # настройки браузера, скриншоты падений и сохранение Allure-отчётов
screenshot_store.py    # реестр страниц для скриншотов
pytest.ini             # настройки pytest
agents/tools/          # launcher, runner, схемы JSON и валидаторы
agents/tests/          # регрессии Agent Harness и фикстуры контрактов
agents/evals/          # эталонные ожидания запусков
.kimi-code/agents/     # роли Kimi Code
.kimi-code/skills/     # навыки и DOM-инвентарь
.kimi-code/hooks/      # установщик, защита файлов и линт
data/nvda/             # тестовые данные NVDA
data/checklists/       # канонические чек-листы
data/runs/             # локальные артефакты запусков
reports/               # локальные результаты и HTML-отчёты pytest по прогонам
```

QA Framework запускается через pytest и Playwright. Agent Harness создаёт, расширяет и проверяет покрытие.

## Выбор сценария работы

| Workflow | Задача |
| --- | --- |
| Create Tests | Создать тесты страницы, для которой ещё отсутствует канонический чек-лист |
| Extend Coverage | Добавить сценарии к существующему чек-листу |
| Review Existing | Проверить существующие тесты |
| Fix Failed Tests | Разобрать и исправить падения тестов |

Передайте URL, тикер, вкладку и цель. Для ревью или исправления можно указать тестовый файл и приложить лог.
Для новой страницы подготовьте изменения в отдельной Git-ветке и передайте их на согласование через Pull Request.

Launcher ограничивает вызов субагента 10 минутами. Для другого лимита укажите миллисекунды:

```powershell
python agents/tools/launch_kimi.py --timeout-ms 900000
```

При прямом запуске Kimi лимит задаётся переменной `KIMI_SUBAGENT_TIMEOUT_MS`.
Для диагностики доставки событий используйте `--trace-file` в режиме `-p`.
Время этапов и инструментов берите из `timings.jsonl`, поскольку CLI может буферизовать поток событий.

## Create Tests и Quality Gates

```text
Анализ → A → тест-дизайн → B → утверждение чек-листа → автоматизация → C → ревью → D → pytest
```

| Gate | Что проверяет runner |
| --- | --- |
| A | Схему `analysis.json`, run-id и время анализа |
| B | Схему чек-листа, run-id и SHA-256 исходного анализа |
| C | Артефакты и границы изменений, Ruff, длину строк и связь чек-листа с собранными тестами |
| D | Схему и run-id отчёта независимого ревью |

На этапе `approval` оркестратор показывает чек-лист и ждёт решения пользователя.
Runner связывает утверждение с SHA-256 показанного чек-листа и проверяет кандидата после Gate C.
При вердикте `approve` runner запускает целевой pytest, сохраняет лог, код выхода и результаты Allure.
Канонический чек-лист публикуется только после успешного целевого прогона.

Провал gate или незавершённый вызов агента допускает одну повторную попытку на этапе.
Лимит ревью — три раунда, включая первый. После замечаний ревью или падения pytest runner может вернуть
кандидата на автоматизацию в пределах лимита. После исчерпания попыток запуск завершится отчётом.

Прежние сценарии используют отдельные команды `gate`, `promote` и `finish`.
В прежнем Gate C обязательна непустая сводка pytest из `automation-result.json`, совпадающая с логом.
При Extend Coverage сохраните все прежние пункты канонического чек-листа и добавьте новые.

## Возобновление и диагностика запуска

Из корня проекта в активированном окружении проверьте состояние по ID:

```powershell
$run = Read-Host 'Run ID'
python agents/tools/pipeline.py status --run $run --brief
```

В Create Tests следуйте полю `next_action`. Перед вызовом субагента используйте `agent-start`.
После получения результата вызывайте `advance --brief` для текущей стадии. При тайм-ауте или ошибке
передайте `--agent-outcome timeout` или `--agent-outcome error` и следуйте решению runner о повторе.

Если нужно утвердить уже показанный чек-лист на этапе `approval`, используйте SHA-256 из `status`:

```powershell
$approval = Read-Host 'approval_sha256'
python agents/tools/pipeline.py advance --run $run --stage approval --approve $approval
```

Если чек-лист требует правок, используйте `advance --run $run --stage approval --revise`.
После обновления сценариев повторите Gate B на стадии `design` и согласуйте новую версию.

Запуск `gate C` вручную относится к прежним workflow. Для Create Tests проверки выполняет `advance`.

```powershell
python agents/tools/pipeline.py gate C --run $run
python agents/tools/run_report.py "data/runs/$run"
```

### Артефакты запуска

Runner присваивает ID формата `YYYYMMDD-HHMMSS-<ticker>-<tab>-<rand4>`.
Дата и время в ID берутся из локального времени запуска. `test-designer` сохраняет чек-лист
в `data/runs/<run-id>/02-design/checklist.json`. После утверждения Runner сохраняет снимок
`approved-checklist.json` в той же папке для workflow Create Tests.

```text
data/runs/<run-id>/
  run.json             # задача, workflow и цель
  state.json           # стадия, утверждение и попытки Create Tests
  gates.jsonl          # результаты Quality Gates
  timings.jsonl        # этапы, вызовы агентов и инструменты
  run-report.json      # итоговый отчёт
  git-diff.txt         # изменения запуска
  01-analysis/         # analysis.json, analysis.md, dom_inventory.json
  02-design/           # checklist.json и approved-checklist.json
  03-automation/       # automation-result.json, логи pytest и результаты Allure
  04-review/           # отчёты round-<N>.json
```

Служебные пробы и их вывод храните в `scratch/` соответствующей фазы.
Для разбора падения используйте лог pytest, скриншот Allure и повторный целевой прогон.
При необходимости добавьте `--tracing=retain-on-failure` на время диагностики.

Если `run-report.json` содержит `pytest.allure`, откройте отчёт запуска:

```powershell
$report = Get-Content "data/runs/$run/run-report.json" -Raw | ConvertFrom-Json
allure serve "data/runs/$run/$($report.pytest.allure)"
```

## Обслуживание хуков

Для установки или обновления хуков выполните `python .kimi-code/hooks/install.py` из корня проекта.
Установщик добавляет недостающие записи и обновляет устаревшие пути текущей копии.
Он использует `$KIMI_CODE_HOME/config.toml` или `~/.kimi-code/config.toml`.
Он проверяет TOML, вызывает `kimi doctor config` при наличии Kimi в `PATH` и сохраняет резервную копию.
При отключённом отслеживании конфига выполните `/reload` в Kimi.

`pre_write_guard.py` блокирует `Edit` и `Write` для защищённых файлов.
`post_write_lint.py` сообщает о нарушениях после записи. Список файлов и охват линта см. в [AGENTS.md](AGENTS.md).

## Регрессия Agent Harness

После изменений агентов, навыков, хуков или runner выполните регрессии контрактов:

```powershell
python -m pytest -o addopts= agents/tests/ -v
```

После сквозного запуска сверяйте артефакты со спецификацией из `agents/evals/`.
`eval_run.py` читает записи существующего запуска из `data/runs/`. В свежем клоне есть только спецификация.
Для исторического эталона Overview используйте:

```powershell
python agents/tools/eval_run.py agents/evals/tsla-overview.json
```

Спецификация задаёт run-id, требуемые завершённые фазы, пороги pytest, вердикт ревью и лимит провалов gates.
