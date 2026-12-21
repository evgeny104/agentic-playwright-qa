# Agentic Playwright QA — правила проекта

QA Framework (`pages/` и `tests/`) запускается независимо от Agent Harness (`.kimi-code/`).
Стек закреплён в `requirements.txt`: Python 3.14 (`.venv`), синхронный Playwright и pytest. Используй POM.
Установка — в [README.md](README.md), команды и структура — в [GUIDE.md](GUIDE.md).

## Правила написания тестов

- Локаторы по приоритету: `get_by_role(..., name=...)`, `get_by_label(...)`, `get_by_text(...)` или
  `get_by_placeholder(...)`, семантический CSS, структурный CSS. Структурный CSS и XPath требуют обоснования.
- Используй web-first ожидания. Проверяй текст, видимость, URL, title и наблюдаемое состояние интерфейса.
  CSS-классы, HTML-структуру и внутренние атрибуты не проверяй. В новых фикстурах и анализе не используй `networkidle`.
- Один тест — один сценарий без `if` и `try/except`. В POM `try/except` допустим для оборачивания в `AssertionError`.
- Каждый тест получает отдельный `Page` и проходит в любом порядке. По образцу `_open_page` в
  `tests/nvda/conftest.py` зарегистрируй `_pages[request.node.nodeid] = page` и удали запись в `finally`.
- Браузер выбирай через `--browser chromium|firefox|webkit`, headless — через `-o addopts=`.
  `slow_mo: 1300` в корневом `conftest.py` используется для демонстрации.
- При падении используй лог, скриншот из `_pages` и целевой повтор. Для диагностики доступен
  `--tracing=retain-on-failure`.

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

## Защита файлов и линт

Не изменять без отдельного согласования: корневой `conftest.py`, `pytest.ini`, `screenshot_store.py`,
`requirements.txt`, эталонные файлы из правила 8 (кроме расширения общей функциональности).

- `.kimi-code/hooks/pre_write_guard.py` блокирует `Edit` и `Write` для четырёх указанных корневых файлов.
  Попроси пользователя внести правку самостоятельно или явно подтвердить снятие защиты.
- `post_write_lint.py` сообщает о нарушениях после записи. Для Python в `pages/`, `tests/` и `.kimi-code/`
  проверяет Ruff, длину строк и запрещённые паттерны. Для Markdown в `.kimi-code/`, чек-листов JSON
  в `.kimi-code/data/checklists/` и `AGENTS.md` проверяет длину строк. Настройка хуков описана в [GUIDE.md](GUIDE.md).

## Правила Agent Harness

- Запускай Kimi через `python .kimi-code/harness/tools/launch_kimi.py`. Используй режим Ask When Needed.
  При запросе разрешений для pytest, Ruff и записи файлов согласуй «Approve for this session».
- Выбирай workflow по задаче. В Create Tests следуй `next_action` из `status --brief` и `advance --brief`.
  Регистрируй вызов через `agent-start`. Субагентов вызывай последовательно, переходы проходят Quality Gates A–D.
- Один вызов субагента выполняет одну задачу. Передай артефакт оркестратору и заверши ход.
  На повтор или следующий раунд ревью вызывай новый экземпляр роли.
- Передавай контекст между агентами только через файлы текущего запуска в `.kimi-code/data/runs/<run-id>/`.
  Пробы и их вывод сохраняй в `scratch/` своей фазы.
- В Create Tests жди явного утверждения чек-листа пользователем перед автоматизацией.
- При тайм-ауте или ошибке субагента передай исход в Runner и следуй его решению о повторе.
- Соблюдай лимит: один повтор на этап и до трёх раундов ревью, включая первый. При исчерпании лимита дай отчёт.
- В Create Tests Runner сохраняет чек-лист в `.kimi-code/data/checklists/` после одобрения reviewer и успешного pytest.
- При Extend Coverage сохрани старые пункты канонического чек-листа и добавь новые.
- Подтверждай результаты фактическим логом pytest. В отчёте указывай вердикт ревью, diff и доступные артефакты.

## Проверка изменений Harness

После изменений промптов, навыков, хуков или инструментов запусти `.kimi-code/harness/tests/` (уровни 1–2).
После сквозного запуска сверь артефакты по спецификации из `.kimi-code/harness/evals/` (уровень 3).
Команды — в [GUIDE.md](GUIDE.md).
