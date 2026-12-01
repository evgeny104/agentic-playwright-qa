# PlaywrightDemo

UI-автотесты для [metatrader.com](https://www.metatrader.com/). Python + Playwright + pytest + Allure. POM-архитектура.

**Стек:** Python 3.14 • Playwright 1.61 • pytest 9.1.1 • Allure 2.13.5

## Документация

| Файл | Назначение | Для кого |
|---|---|---|
| `README.md` | Обзор, установка, запуск тестов, ссылки | все, кто открыл репозиторий |
| `GUIDE.md` | Управление системой: пайплайн, runner, хуки, evals | ты и коллеги |
| `AGENTS.md` | Правила и конвенции | агенты (грузится в их контекст) |

---

## Установка

```bash
pip install -r requirements.txt
playwright install chromium
python tools/hooks/install.py   # подключить хуки Kimi Code (guard + lint на Edit/Write)
```

## Запуск тестов

```bash
# все тесты (headed, см. pytest.ini)
pytest tests/

# headless-прогон без правки pytest.ini
pytest -o addopts="" tests/

# все тесты + собрать Allure-отчёт
pytest tests/ --alluredir=reports/allure_report

# один модуль (NVDA / AAPL / TSLA / search)
pytest tests/nvda/
pytest tests/tsla/

# один тест по имени
pytest tests/nvda/test_statistics.py::TestStatisticsPage::test_valuation_metric_present
```

## Allure-отчёт

```bash
allure serve reports/allure_report
```

При падении теста в отчёте: шаги воспроизведения, блок **Expected vs Actual**, скриншот страницы.

## Структура

```
pages/
  base_page.py        # BasePage + helpers _expect_visible / _expect_text / ...
  symbol_base_page.py # SymbolBasePage: TABS, go_to_tab, assert_all_tabs_visible
  search/             # HomePage
  nvda/               # 5 вкладок акции NVDA
  aapl/               # Overview AAPL
  tsla/               # Overview TSLA (создан Kimi-пайплайном)

tests/
  search/  nvda/  aapl/  tsla/
  harness/            # регрессионные тесты самого harness (хуки, runner, валидаторы)

data/
  nvda/               # тестовые данные
  checklists/         # канонические checklist (JSON), коммитятся
  runs/<run-id>/      # артефакты агентских запусков (в .gitignore; структура — в GUIDE.md)

evals/                # эталонные ожидания ранов для tools/eval_run.py

tools/                # pipeline.py (runner: init/gate/status/promote/finish),
                      # validate_artifact.py, check_traceability.py, check_line_length.py,
                      # run_report.py, eval_run.py, schemas/
  hooks/              # хуки Kimi Code: pre_write_guard.py, post_write_lint.py, install.py
.kimi-code/
  agents/             # qa-orchestrator, page-analyst, test-designer, test-automator, test-reviewer
  skills/             # pw-page-analysis, pw-test-design, pw-pom-conventions, pw-review, pw-failure-triage
```

---

## AI-driven workflow (Kimi Code)

Покрытие страниц тестами выполняет агентская система Kimi Code. Правила проекта — в
[`AGENTS.md`](./AGENTS.md) (загружается в контекст всех агентов автоматически).

```
URL + задача
     │
     ▼
qa-orchestrator ── runner tools/pipeline.py ── gates A–D, data/runs/<run-id>/
     │ последовательно, по одному
     ├─► page-analyst    → 01-analysis/  (analysis.json, DOM-инвентарь, сценарии)
     ├─► test-designer   → 02-design/    (checklist.json, ID <TICKER>-<TAB>-NNN)
     ├─► test-automator  → 03-automation/ (pages/, tests/, прогон pytest, логи)
     └─► test-reviewer   → 04-review/    (вердикт approve / request_changes / reject)
```

Механика пайплайна — в коде runner'а `tools/pipeline.py` (init / gate / status / promote /
finish), а не в промпте: он генерирует run-id, создаёт структуру рана, выполняет все
проверки gates, пишет журнал `gates.jsonl`, следит за лимитом итераций ревью и собирает
телеметрию `run-report.json`.

### Как запускать

```bash
kimi --agent qa-orchestrator
```

Задача — естественным языком (URL + что проверить). Workflow (Create Tests / Extend
Coverage / Review Existing / Fix Failed Tests), команды runner'а, хуки, телеметрия
и регрессионные проверки — в руководстве [`GUIDE.md`](./GUIDE.md).

### Контроль качества

| Инструмент | Назначение |
|---|---|
| `tools/pipeline.py` | Runner пайплайна: init рана, gates A–D, status, promote checklist, телеметрия |
| `tools/validate_artifact.py` | Валидация артефактов агентов по JSON Schema (`tools/schemas/`) |
| `tools/check_traceability.py` | Двусторонняя сверка checklist ↔ тесты по `@allure.label("checklist_id", ...)` |
| `tools/check_line_length.py` | Лимит 121 символ для всех изменённых текстовых файлов |
| `tools/run_report.py` | Агрегация телеметрии рана в `run-report.json` |
| `tools/eval_run.py` | Сверка реального рана с эталонными ожиданиями из `evals/` |
| `ruff check` | Python-линт (line-length = 121, E501) |

### Принципы пайплайна

- **Файловые контракты** — контекст между агентами только через артефакты `data/runs/<run-id>/`.
- **Каждый запуск изолирован** — уникальный run-id, защита от устаревших артефактов (sha256-связка).
- **Traceability** — каждый автотест связан с пунктом checklist, каждый automated-пункт имеет тест.
- **Честность** — «тесты зелёные» только с реальным логом прогона.
- **Human-in-the-loop** — подтверждение действий и финальное решение за разработчиком.
