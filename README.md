# Agentic Playwright QA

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

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Для агентского запуска нужен Kimi CLI. Из корня проекта в терминале VS Code или PyCharm
подключи проектные хуки командой `python .kimi-code/hooks/install.py` и перезапусти Kimi.
Для самостоятельного запуска Pytest достаточно Python и установленных браузеров.

## Запуск тестов

```bash
# все UI-тесты (headed, см. pytest.ini)
pytest tests/

# headless-прогон без правки pytest.ini
pytest -o addopts="" tests/

# все UI-тесты + собрать результаты Allure
pytest tests/ --alluredir=reports/allure_report

# один модуль (NVDA / AAPL / TSLA / search)
pytest tests/nvda/
pytest tests/tsla/

# один тест по имени
pytest tests/nvda/test_statistics.py::TestStatisticsPage::test_valuation_metric_present

# регрессии агентской инфраструктуры
python -m pytest -o addopts="" agents/tests/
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
  runs/<run-id>/      # артефакты агентских запусков (в .gitignore; структура — в GUIDE.md)

agents/
  tools/              # runner, схемы JSON, проверки, телеметрия
  tests/              # регрессии harness и эталонные артефакты
  evals/              # эталонные ожидания сквозных запусков
.kimi-code/
  agents/             # qa-orchestrator, page-analyst, test-designer, test-automator, test-reviewer
  skills/             # pw-page-analysis, pw-test-design, pw-pom-conventions, pw-review, pw-failure-triage
  hooks/              # guard, lint и установщик для Kimi
```

---

## Разработка автотестов в Kimi CLI

Покрытие страниц тестами выполняет агентская система Kimi Code. Правила проекта — в
[`AGENTS.md`](./AGENTS.md) (загружается в контекст всех агентов автоматически).

```
URL + задача
     │
     ▼
qa-orchestrator ── runner agents/tools/pipeline.py ── gates A–D, data/runs/<run-id>/
     │ последовательно, по одному
     ├─► page-analyst    → 01-analysis/  (analysis.json, DOM-инвентарь, сценарии)
     ├─► test-designer   → 02-design/    (checklist.json, утверждение пользователем)
     ├─► test-automator  → 03-automation/ (Page Objects и UI-тесты)
     └─► test-reviewer   → 04-review/    (вердикт approve / request_changes / reject)
```

Для Create Tests runner `agents/tools/pipeline.py` определяет порядок стадий, проверяет
артефакты и лимиты повторов, сохраняет утверждение checklist и запускает pytest после ревью.
В итоговом отчёте — Git Diff, вердикт reviewer, лог и код выхода pytest.

### Как запускать

```bash
python agents/tools/launch_kimi.py
```

Для демо передай URL новой вкладки и укажи, что проверить. Утверди предложенный
checklist в диалоге Kimi. Workflow (Create Tests / Extend
Coverage / Review Existing / Fix Failed Tests), команды runner'а, хуки, телеметрия
и регрессионные проверки — в руководстве [`GUIDE.md`](./GUIDE.md).

## Контуры проекта

- **QA Framework** — `pages/`, `tests/` и настройки Pytest. Локальный запуск и будущий CI используют
  `python -m pytest`. Запуску достаточно Python, зависимостей проекта и браузера Playwright.
- **Agent Harness** — `agents/`, `.kimi-code/` и артефакты ранов. Kimi и runner участвуют в разработке,
  актуализации и ревью тестов. Результат работы агента готовится в отдельной Git-ветке
  и проходит человеческое согласование через Pull Request. Одобрение reviewer входит в проверки разработки.

### Контроль качества

| Инструмент | Назначение |
|---|---|
| `agents/tools/pipeline.py` | Runner пайплайна: этапы, утверждение, ретраи, gates A–D, pytest, телеметрия |
| `agents/tools/validate_artifact.py` | Валидация артефактов агентов по JSON Schema (`agents/tools/schemas/`) |
| `agents/tools/check_traceability.py` | Двусторонняя сверка checklist ↔ тесты по `@allure.label("checklist_id", ...)` |
| `agents/tools/check_line_length.py` | Лимит 121 символ для всех изменённых текстовых файлов |
| `agents/tools/run_report.py` | Агрегация телеметрии рана в `run-report.json` |
| `agents/tools/eval_run.py` | Сверка реального рана с эталонными ожиданиями из `agents/evals/` |
| `ruff check` | Python-линт (line-length = 121, E501) |

### Принципы пайплайна

- **Файловые контракты** — контекст между агентами только через артефакты `data/runs/<run-id>/`.
- **Каждый запуск изолирован** — уникальный run-id, защита от устаревших артефактов (sha256-связка).
- **Traceability** — каждый автотест связан с пунктом checklist, каждый automated-пункт имеет тест.
- **Честность** — «тесты зелёные» только с реальным логом прогона.
- **Human-in-the-loop** — подтверждение действий и финальное решение за разработчиком.
