# Руководство по управлению агентской системой

Как запускать пайплайн покрытия тестами, управлять ранами, хуками и регрессионными
проверками harness. Правила проекта (для агентов) — в `AGENTS.md`, обзор — в `README.md`.

## 1. Запуск пайплайна (основной сценарий)

```bash
kimi --agent qa-orchestrator
```

Задача пишется естественным языком — оркестратор сам извлекает URL, тикер, вкладку
и выбирает workflow:

| Хочешь | Пиши, например |
|---|---|
| Покрыть новую страницу | «Покрой тестами вкладку Dividends акции NVDA» + URL страницы |
| Расширить покрытие | «Расширь покрытие вкладки Overview TSLA: добавь негативные сценарии» |
| Только ревью | «Проведи ревью существующих тестов tests/aapl/» |
| Чинить падения | «Разбери и исправь падающие тесты в tests/tsla/» |

URL указывай прямо в тексте задачи, например:
https://www.metatrader.com/en/symbols/nasdaq/nvda/dividends

Workflow выбирается автоматически: если канонический checklist
`data/checklists/<ticker>/<tab>.json` уже есть — это Extend Coverage, иначе Create Tests.

Дальше без участия пользователя:

```
page-analyst → Gate A → test-designer → Gate B → test-automator → Gate C → test-reviewer → Gate D
```

Между фазами оркестратор вызывает runner (`tools/pipeline.py`) — gates проверяются кодом.
В конце — итоговый отчёт с реальными числами pytest и вердиктом ревью.

В начале рана оркестратор попросит «Approve for this session» для pytest/ruff/Write —
подтверди, чтобы не отвечать на диалоги разрешений при каждом прогоне.

## 2. Команды runner'а

Оркестратор вызывает их внутри пайплайна, но все доступны и напрямую:

```bash
# состояние рана: какие gates пройдены/провалены, сколько раундов ревью
python tools/pipeline.py status --run 20261201-193936-demo-tab-8dd1

# прогнать gate вручную (перепроверка после ручной правки артефакта)
python tools/pipeline.py gate C --run <run-id>

# телеметрия рана (то же, что pipeline.py finish)
python tools/run_report.py data/runs/<run-id>/

# сверка рана с эталонными ожиданиями
python tools/eval_run.py evals/tsla-overview.json
```

Типичное применение `status`: сессия оборвалась посреди рана — в новой сессии команда
показывает, на каком gate остановились.

## 3. Хуки Kimi Code (работают автоматически)

После установки (`python tools/hooks/install.py`) и `/reload` или новой сессии:

- **pre_write_guard** блокирует правки `conftest.py`, `pytest.ini`, `screenshot_store.py`,
  `requirements.txt`. Если правка реально нужна — внеси её сам или явно подтверди
  снятие защиты;
- **post_write_lint** после каждой записи `*.py` в `pages/`, `tests/`, `tools/` сообщает
  агенту о нарушениях (sleep, XPath, голый expect/assert в POM, длина строки, ruff) —
  агент исправляет сразу, не дожидаясь ревью.

Управление: `install.py` — установка/проверка регистрации (идемпотентно); удаление —
убрать блоки `[[hooks]]` из `~/.kimi-code/config.toml`.

## 4. Регрессионные проверки harness

После любой правки промптов агентов, скиллов, хуков или `tools/`:

```bash
pytest -o addopts="" tests/harness/ -v     # 26 тестов, ~1 секунда
```

После реального прогона пайплайна добавь спеку в `evals/` (скопируй `tsla-overview.json`,
поменяй run-id и пороги) и сверяй через `eval_run.py` — так копится библиотека эталонов.

## 5. Структура рана

```
data/runs/<run-id>/
  run.json                 # задача, workflow, тикер/вкладка
  gates.jsonl              # журнал: каждая попытка каждого gate
  run-report.json          # телеметрия (после finish)
  01-analysis/             # analysis.json, analysis.md, dom_inventory.json, scratch/
  02-design/               # checklist.json — контракт автоматизации
  03-automation/           # automation-result.json, notes, logs/pytest.log
  04-review/               # round-1.json, round-2.json — вердикты и находки
```

Канонический checklist после approve: `data/checklists/<ticker>/<tab>.json` (коммитится).

## Шпаргалка

| Задача | Команда |
|---|---|
| Новый прогон пайплайна | `kimi --agent qa-orchestrator` + задача текстом |
| Состояние рана | `python tools/pipeline.py status --run <id>` |
| Проверить harness после правок | `pytest -o addopts="" tests/harness/ -v` |
| Сверить ран с эталоном | `python tools/eval_run.py evals/<name>.json` |
| Все UI-тесты (headed) | `pytest tests/ -v` |
| Все UI-тесты (headless) | `pytest -o addopts="" tests/ -v` |
| Allure-отчёт | `allure serve reports/allure_report` |
