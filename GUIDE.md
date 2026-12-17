# Руководство по управлению агентской системой

Как запускать пайплайн покрытия тестами, управлять ранами, хуками и регрессионными
проверками harness. Правила проекта (для агентов) — в `AGENTS.md`, обзор — в `README.md`.

## 1. Запуск пайплайна (основной сценарий)

```bash
python agents/tools/launch_kimi.py
```

Задача пишется естественным языком — оркестратор сам извлекает URL, тикер, вкладку
и выбирает workflow:

| Хочешь | Пиши, например |
|---|---|
| Покрыть новую страницу | «Создай тесты для новой вкладки» + URL, тикер, вкладка и цель |
| Расширить покрытие | «Расширь покрытие вкладки Overview TSLA: добавь негативные сценарии» |
| Только ревью | «Проведи ревью существующих тестов tests/aapl/» |
| Чинить падения | «Разбери и исправь падающие тесты в tests/tsla/» |

URL указывай прямо в тексте задачи, например:
https://www.metatrader.com/en/symbols/nasdaq/nvda/dividends

Workflow выбирается автоматически: если канонический checklist
`data/checklists/<ticker>/<tab>.json` уже есть — это Extend Coverage, иначе Create Tests.

Для Create Tests runner фиксирует утверждение checklist до автоматизации:

```
page-analyst → Gate A → test-designer → Gate B → утверждение checklist
→ test-automator → Gate C → test-reviewer → Gate D → pytest
```

Kimi показывает сценарии и ожидает ответа. После утверждения runner проверяет порядок
фаз, управляет повторами и запускает pytest. В конце Kimi показывает Git Diff, вердикт ревью,
результаты pytest и путь к Allure. При исчерпании попыток checklist остаётся в каталоге запуска.

В начале рана оркестратор попросит «Approve for this session» для pytest/ruff/Write —
подтверди, чтобы не отвечать на диалоги разрешений при каждом прогоне.

Launcher запускает Kimi CLI с лимитом 10 минут на вызов субагента. Чтобы изменить лимит,
передай `--timeout-ms 900000` или задай `KIMI_SUBAGENT_TIMEOUT_MS` перед обычным запуском Kimi.
В опциональном режиме `--trace-file <path> -- -p "<задача>"` launcher записывает интервалы между
доставкой пар событий Kimi. CLI может буферизовать поток, поэтому это диагностика доставки.
Для фактических длительностей используй timings.jsonl и измерения runner и Playwright.

## 2. Команды runner'а

Оркестратор вызывает их внутри пайплайна, но все доступны и напрямую:

```bash
# состояние рана: какие gates пройдены/провалены, сколько раундов ревью
python agents/tools/pipeline.py status --run 20261201-193936-demo-tab-8dd1

# для Create Tests — проверить текущую стадию и записать переход
python agents/tools/pipeline.py advance --run <run-id> --stage <stage>

# для прежних workflow — перепроверить gate
python agents/tools/pipeline.py gate C --run <run-id>

# телеметрия рана (то же, что pipeline.py finish)
python agents/tools/run_report.py data/runs/<run-id>/

# сверка рана с эталонными ожиданиями
python agents/tools/eval_run.py agents/evals/tsla-overview.json
```

Типичное применение `status`: сессия оборвалась посреди рана — в новой сессии команда
показывает, на каком gate остановились.

## 3. Хуки Kimi Code (работают автоматически)

После установки (`python .kimi-code/hooks/install.py`) и `/reload` или новой сессии:

- **pre_write_guard** блокирует правки `conftest.py`, `pytest.ini`, `screenshot_store.py`,
  `requirements.txt`. Если правка реально нужна — внеси её сам или явно подтверди
  снятие защиты;
- **post_write_lint** после каждой записи `*.py` в `pages/`, `tests/`, `agents/tools/` сообщает
  агенту о нарушениях (sleep, XPath, голый expect/assert в POM, длина строки, ruff) —
  агент исправляет сразу, не дожидаясь ревью.

Управление: `install.py` — установка/проверка регистрации (идемпотентно); удаление —
убрать блоки `[[hooks]]` из `~/.kimi-code/config.toml`.

## 4. Регрессионные проверки harness

После любой правки промптов агентов, скиллов, хуков или `agents/tools/`:

```bash
python -m pytest -o addopts="" agents/tests/ -v
```

После реального прогона пайплайна добавь спеку в `agents/evals/` (скопируй `tsla-overview.json`,
поменяй run-id и пороги) и сверяй через `eval_run.py` — так копится библиотека эталонов.

## 5. Структура рана

```
data/runs/<run-id>/
  run.json                 # задача, workflow, тикер/вкладка
  state.json               # текущий этап, утверждение и попытки Create Tests
  gates.jsonl              # журнал: каждая попытка каждого gate
  timings.jsonl            # этапы, вызовы агентов, инструменты runner и Playwright
  run-report.json          # телеметрия (после finish)
  git-diff.txt             # изменения запуска, включая новые файлы
  01-analysis/             # analysis.json, analysis.md, dom_inventory.json, scratch/
  02-design/               # checklist.json и утверждённая версия approved-checklist.json
  03-automation/           # automation-result.json, логи pytest и результаты Allure по раундам
  04-review/               # round-1.json, round-2.json — вердикты и находки
```

Канонический checklist Create Tests публикуется после одобрения reviewer и успешного pytest.
Путь в репозитории — `data/checklists/<ticker>/<tab>.json`.

## Шпаргалка

| Задача | Команда |
|---|---|
| Новый прогон пайплайна | `python agents/tools/launch_kimi.py` + задача текстом |
| Состояние рана | `python agents/tools/pipeline.py status --run <id>` |
| Проверить harness после правок | `pytest -o addopts="" agents/tests/ -v` |
| Сверить ран с эталоном | `python agents/tools/eval_run.py agents/evals/<name>.json` |
| Все UI-тесты (headed) | `pytest tests/ -v` |
| Все UI-тесты (headless) | `pytest -o addopts="" tests/ -v` |
| Allure-отчёт | `allure serve reports/allure_report` |
