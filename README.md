# PlaywrightDemo

UI-автотесты для [metatrader.com](https://www.metatrader.com/). Python + Playwright + pytest + Allure. POM-архитектура.

**Стек:** Python 3.14 • Playwright 1.61 • pytest 9.1.1 • Allure 2.13.5

---

## Установка

```bash
pip install -r requirements.txt
playwright install chromium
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

data/
  nvda/               # тестовые данные
  checklists/         # канонические checklist (JSON), коммитятся
  runs/<run-id>/      # артефакты агентских запусков (в .gitignore)

tools/                # validate_artifact.py, check_traceability.py, check_line_length.py, schemas/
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
qa-orchestrator ── gates A–D ── run-id, артефакты в data/runs/<run-id>/
     │ последовательно, по одному
     ├─► page-analyst    → analysis.json (DOM-инвентарь, сценарии)
     ├─► test-designer   → checklist.json (техники тест-дизайна, ID <TICKER>-<TAB>-NNN)
     ├─► test-automator  → pages/<ticker>/, tests/<ticker>/, прогон pytest
     └─► test-reviewer   → вердикт approve / request_changes / reject (read-only)
```

### Как запускать

```bash
kimi --agent qa-orchestrator
```

Далее задача естественным языком, например: «Покрой тестами вкладку Overview акции TSLA
(nasdaq), URL https://www.metatrader.com/en/symbols/nasdaq/tsla».

Оркестратор сам выбирает workflow (Create Tests / Extend Coverage / Review Existing /
Fix Failed Tests), прогоняет quality gates между агентами и возвращает итоговый отчёт
с реальным логом pytest. Максимум 3 итерации ревью-правок.

### Контроль качества

| Инструмент | Назначение |
|---|---|
| `tools/validate_artifact.py` | Валидация артефактов агентов по JSON Schema (`tools/schemas/`) |
| `tools/check_traceability.py` | Двусторонняя сверка checklist ↔ тесты по `@allure.label("checklist_id", ...)` |
| `tools/check_line_length.py` | Лимит 121 символ для всех изменённых текстовых файлов |
| `ruff check` | Python-линт (line-length = 121, E501) |

### Принципы пайплайна

- **Файловые контракты** — контекст между агентами только через артефакты `data/runs/<run-id>/`.
- **Каждый запуск изолирован** — уникальный run-id, защита от устаревших артефактов (sha256-связка).
- **Traceability** — каждый автотест связан с пунктом checklist, каждый automated-пункт имеет тест.
- **Честность** — «тесты зелёные» только с реальным логом прогона.
- **Human-in-the-loop** — подтверждение действий и финальное решение за разработчиком.
