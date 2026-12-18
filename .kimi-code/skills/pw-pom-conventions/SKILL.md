---
name: pw-pom-conventions
description: Конвенции POM проекта — структура тикера, фикстуры, _expect_*, allure-разметка, checklist_id
whenToUse: При создании или правке Page Object и тестов (агент test-automator)
---

# Конвенции POM

Источник истины — `AGENTS.md`. Здесь — рабочая выжимка для автоматизации.

## Структура нового тикера

- `pages/<ticker>/<ticker>_page.py`: класс `<Ticker>BasePage(SymbolBasePage)` с атрибутами
  `BASE_URL`, `URL`, `_URL_PATTERN` и свойством `symbol_heading` — эталон `pages/nvda/nvda_page.py`.
- Страница вкладки: класс от `<Ticker>BasePage`, `URL = <Ticker>BasePage.BASE_URL + "/<tab>"`,
  `_URL_PATTERN` через re.compile, фрагмент пути без ^/$ — эталон `pages/nvda/symbol_page.py`.
- `tests/<ticker>/conftest.py`: фикстуры по паттерну `_open_page` (эталон
  `tests/nvda/conftest.py`): `_pages[request.node.nodeid] = page`, goto под allure.step,
  pop в finally.
- `tests/<ticker>/test_<tab>.py`: `@allure.feature` на классе, `@allure.title` на методе.

## Код

- Проверки в POM — только `self._expect_visible/_expect_text/_expect_contains_text/_expect_url/_expect_page_title`.
- Локаторы — только свойства/методы POM; в тестовых файлах локаторов нет.
- Приоритет локаторов: get_by_role → get_by_label → get_by_text/placeholder → семантический CSS.
- Каждый тест: `@allure.label("checklist_id", "<TICKER>-<TAB>-NNN")` — строго декоратором
  на методе, аргументы — константные строки. Метки на классе и `allure.dynamic.label`
  запрещены: AST-конвенция traceability их не видит.
- Один тест = один checklist ID; каждый automated-пункт checklist получает тест.
- Язык: allure.step/description/AssertionError — русский; код и имена — английский.
- Запрещены: async API Playwright, time.sleep/wait_for_timeout, голый assert в POM,
  if/try в тестах, комментарии TODO/FIXME, строки длиннее 121 символа.

## Команды

```bash
pytest -o addopts="" tests/<ticker>/ -v --alluredir=reports/allure_report   # headless-прогон
python .kimi-code/harness/tools/check_traceability.py --checklist <checklist.json>             # traceability
ruff check <изменённые .py>                                                 # линт
python .kimi-code/harness/tools/check_line_length.py <изменённые файлы>                        # длина строк
```

Флага --headless в pytest-playwright 0.8.0 нет; headless — только `-o addopts=""`.
slow_mo=1300 в корневом conftest.py — осознанная настройка демо, не «чинить».

## Reuse-first

Перед созданием файла — Grep по `pages/` и `tests/`: существующие BasePage, фикстуры,
методы. Расширяй общий код (`SymbolBasePage`), не копируй логику в тикер.
