# PlaywrightDemo — правила проекта (Kimi Code)

UI-автотесты для metatrader.com. Стек: Python 3.14 (`.venv`), Playwright 1.61 (sync API), pytest 9.1.1,
pytest-playwright 0.8.0, allure-pytest 2.13.5. Архитектура — Page Object Model.

Этот файл автоматически загружается в контекст Kimi Code и всех субагентов. Соблюдать без исключений.

## Структура проекта

```
pages/
  base_page.py          # BasePage: _expect_visible/_expect_text/_expect_contains_text/_expect_url/_expect_page_title
  symbol_base_page.py   # SymbolBasePage(BasePage): TABS, tab_link(), go_to_tab(), assert_all_tabs_visible()
  <ticker>/             # <Ticker>BasePage(SymbolBasePage) + страницы вкладок тикера
  search/               # HomePage
tests/
  <ticker>/conftest.py  # фикстуры вкладок по паттерну _open_page (регистрация _pages + pop в finally)
  <ticker>/test_*.py    # @allure.feature на классе, @allure.title на методе
  harness/              # регрессионные тесты самого harness: хуки, run_report, validate_artifact
    fixtures/           # золотые артефакты (валидные/невалидные) для gate-валидатора
evals/                  # эталонные ожидания ранов (сверка через tools/eval_run.py)
data/
  nvda/                 # тестовые данные
  checklists/           # канонические checklist (JSON), коммитятся
  runs/<run-id>/        # артефакты агентских запусков (в .gitignore), структура — по фазам:
    run.json            # метаданные рана
    gates.jsonl         # журнал gate-проверок (пишет tools/pipeline.py)
    run-report.json     # телеметрия рана, генерируется tools/run_report.py
    01-analysis/        # page-analyst: analysis.json, analysis.md, dom_inventory.json, scratch/
    02-design/          # test-designer: checklist.json, scratch/ (служебные скрипты)
    03-automation/      # test-automator: automation-result.json, automation-notes.md, logs/
    04-review/          # test-reviewer: round-1.json, round-2.json, ...
tools/                  # pipeline.py (runner: init/gate/status/promote/finish),
                        # validate_artifact.py, check_traceability.py, check_line_length.py,
                        # run_report.py, eval_run.py, schemas/
tools/hooks/            # хуки Kimi Code: pre_write_guard.py, post_write_lint.py, _common.py
.kimi-code/agents/      # qa-orchestrator, page-analyst, test-designer, test-automator, test-reviewer
.kimi-code/skills/      # pw-page-analysis, pw-test-design, pw-pom-conventions, pw-review, pw-failure-triage
conftest.py             # корневые фикстуры + screenshot-хук pytest_runtest_logreport
screenshot_store.py     # реестр _pages: dict[str, Page]
pytest.ini              # addopts = --headed
```

## Запуск тестов

```bash
pytest tests/ -v                                # все тесты (headed, см. pytest.ini)
pytest -o addopts="" tests/ -v                  # headless-прогон без правки pytest.ini
pytest tests/ --alluredir=reports/allure_report # с отчётом Allure
allure serve reports/allure_report              # просмотр отчёта
```

Особенности окружения:

- В корневом `conftest.py` задан `slow_mo: 1300` — каждое действие браузера замедлено осознанно (демо).
- Флага `--headless` в pytest-playwright 0.8.0 нет; headless-режим — только через `-o addopts=""`.
- Трассировка при разборе падений: добавить `--tracing=retain-on-failure` в команду запуска;
  постоянно не включать.

## Регрессионные проверки harness

Любая правка промптов агентов, скиллов, хуков или инструментов `tools/` прогоняется
через три уровня (от дешёвого к дорогому):

```bash
pytest -o addopts="" tests/harness/ -v          # уровни 1-2: юнит-тесты + золотые фикстуры
python tools/eval_run.py evals/tsla-overview.json  # уровень 3: сверка реального рана с эталоном
```

Уровень 3 запускается вручную после реального рана пайплайна: спека в `evals/` ссылается
на run-id и фиксирует пороги (фазы done, pytest failed=0, вердикт, лимит провалов gates).

## Правила написания тестов

### 1. Локаторы — как видит пользователь

Приоритет строго сверху вниз; следующий уровень допустим, только если верхний не даёт стабильного
попадания:

1. `get_by_role(..., name=...)` — ARIA-роль + доступное имя.
2. `get_by_label(...)`.
3. `get_by_text(...)` / `get_by_placeholder(...)`.
4. CSS по семантическому тегу/атрибуту: `locator("h1")`, `locator("[aria-label=...]")`.
5. Структурный CSS (`label.row` + `has_text`) — последний эшелон, с комментарием, почему.

CSS-пути вида `div.container > span.btn-primary` и XPath запрещены без комментария-обоснования.

### 2. Только web-first assertions, никаких sleep

Все ожидания — `expect(locator).to_...` в тестах или `self._expect_*(...)` в Page Object.
Запрещены `time.sleep(...)` и `page.wait_for_timeout(...)`.
Исключение: `page.wait_for_load_state("networkidle")` допустим один раз при открытии страницы в фикстуре.

### 3. Изоляция каждого теста

Каждый тест получает собственный `Page` через фикстуру pytest-playwright. Нет общего state, нет
зависимости от порядка выполнения. Фикстура регистрирует `_pages[request.node.nodeid] = page` и удаляет
запись после yield (паттерн `_open_page` в `tests/nvda/conftest.py`).

### 4. Никаких if/try в тестах

Тест — один сценарий, одна ветка. `try/except` в тестах прячет реальную причину падения.
В Page Object `try/except` допустим только для оборачивания в `AssertionError` (см. `BasePage._expect_*`).

### 5. Проверяем поведение, не внутренности

Ассерты — только на видимое пользователю: текст, видимость, URL, title. Запрещено проверять CSS-классы,
точную HTML-структуру и внутренние атрибуты, не отражённые в UX.

### 6. Браузер — через конфиг

Браузер выбирается флагом `--browser chromium|firefox|webkit`, не хардкодится в тестах.

### 7. Независимость от порядка выполнения

Каждый тест проходит и в полном прогоне, и по отдельности, в любом порядке.

### 8. Диагностика падений

Скриншот при падении собирается хуком через `_pages`. Разбор падения: лог + скриншот + повторный
прогон. Запрещено «чинить» падение добавлением sleep.

## Жёсткие правила проекта

1. Проверки в Page Object — только через `self._expect_*`. Голый `expect(...)` в POM запрещён;
   в тестах допустим для простых smoke-проверок.
2. Локаторы — только `@property`/методы внутри Page Object. В тестовых файлах локаторов нет.
3. Allure-разметка: `@allure.step("...")` на публичных методах POM, `with allure.step("..."):` внутри
   методов, `@allure.feature(...)` на тестовом классе, `@allure.title(...)` на тестовом методе.
4. Каждый новый автотест связан с checklist: `@allure.label("checklist_id", "<TICKER>-<TAB>-NNN")`
   строго декоратором на тест-методе (не на классе), с константными аргументами; один тест = один ID.
5. Новый тикер = `pages/<ticker>/<ticker>_page.py` с `<Ticker>BasePage(SymbolBasePage)` и атрибутами
   `BASE_URL`, `URL`, `_URL_PATTERN`, `symbol_heading`. Проверка URL — `self._expect_url(self._URL_PATTERN, ...)`.
6. Язык: `@allure.step`, `description=`, `AssertionError` — на русском; код и имена — на английском.
7. URL-паттерны — через `re.compile`, фрагмент пути без `^`/`$`, кроме случаев точного соответствия.
8. Эталоны стиля: `pages/base_page.py`, `pages/symbol_base_page.py`, `pages/nvda/**`, `pages/aapl/**`,
   `pages/search/**`, `tests/nvda/**`. Если новый тикер требует правки общего кода — расширяй
   `BasePage`/`SymbolBasePage`, а не копируй логику в `<ticker>_page.py`.
9. Запрещены: async-API Playwright; `time.sleep`/`wait_for_timeout` в прикладном коде; голый `assert`
   в POM; комментарии `# TODO`, `# FIXME`.
10. Длина строки — не более 121 символа во всех создаваемых и изменяемых файлах (Python, Markdown,
    JSON, YAML, TOML и другие текстовые; табуляция считается за 1 символ).

## Защищённые файлы

Не изменять без отдельного согласования: корневой `conftest.py`, `pytest.ini`, `screenshot_store.py`,
`requirements.txt`, эталонные файлы из правила 8 (кроме расширения общей функциональности).

Изменение корневого `conftest.py`, `pytest.ini`, `screenshot_store.py` и `requirements.txt`
дополнительно блокируется хуком `tools/hooks/pre_write_guard.py` — попроси пользователя
внести правку самостоятельно или явно подтвердить снятие защиты.

## Хуки Kimi Code

Хуки регистрируются в пользовательском `~/.kimi-code/config.toml` (проектного файла хуков
в Kimi Code нет). После клонирования репозитория выполни `python tools/hooks/install.py` —
скрипт допишет блок `[[hooks]]` с путями текущей машины (идемпотентно, с бэкапом конфига
и валидацией через `kimi doctor`). Сами скрипты — `tools/hooks/`, активны только в этом
проекте (проверка маркера `screenshot_store.py`):

- `pre_write_guard.py` (PreToolUse на Edit/Write) — блокирует запись в защищённые файлы.
- `post_write_lint.py` (PostToolUse на Edit/Write) — проверяет записанные `*.py` в
  `pages/`, `tests/`, `tools/`: ruff, запрещённые паттерны (sleep, async-API, TODO/FIXME,
  XPath, голый expect/assert в POM), длина строки 121; для `.kimi-code/**.md`,
  `data/checklists/**.json` и `AGENTS.md` — только длина строки. Замечания уходят
  в контекст, запись не блокируется.

## AI-пайплайн (Kimi Code)

Покрытие страниц тестами выполняется агентской системой. Запуск: `kimi --agent qa-orchestrator`,
далее задача естественным языком: URL + что проверить.

| Агент | Роль |
|---|---|
| `qa-orchestrator` | main-агент: выбор workflow, диспетчеризация, итоговый отчёт |
| `page-analyst` | исследование страницы и DOM, артефакт `analysis.json` |
| `test-designer` | техники тест-дизайна, артефакт `checklist.json` |
| `test-automator` | создание POM и тестов, прогон pytest |
| `test-reviewer` | независимое read-only ревью checklist и кода |

Механика пайплайна (run-id, каталоги рана, quality gates, журнал `gates.jsonl`, лимит
итераций ревью, promote checklist, телеметрия) — в коде runner'а `tools/pipeline.py`,
а не в промпте: оркестратор вызывает его команды `init`/`gate`/`status`/`promote`/`finish`.

Правила взаимодействия:

- Субагенты вызываются строго последовательно, по одному; следующий — после Gate-проверки предыдущего.
- Контекст между агентами — только файловые артефакты в `data/runs/<run-id>/`, не история диалога.
- run-id: `YYYYMMDD-HHMMSS-<ticker>-<tab>-<rand4>` (генерирует `tools/pipeline.py init`);
  артефакты запуска — только в `data/runs/<run-id>/`, разложенные по фазам
  (`01-analysis/`, `02-design/`, `03-automation/`, `04-review/`); одноразовые
  probe-скрипты и их вывод — в `scratch/` своей фазы.
- Канонический checklist после approve — `data/checklists/<ticker>/<tab>.json`; при Extend Coverage
  run-версия checklist — полная актуальная версия канонического (все старые пункты + новые).
- Максимум 3 итерации ревью-правок; далее — стоп с отчётом по оставшимся находкам.
- Успех заявляется только с реальным логом pytest; «зелёный без прогона» запрещён.
- Режим разрешений: Ask When Needed; для `pytest`/`ruff`/Write — «Approve for this session».

Workflow: Create Tests (полный цикл), Review Existing, Extend Coverage, Fix Failed Tests —
оркестратор выбирает по формулировке задачи.
