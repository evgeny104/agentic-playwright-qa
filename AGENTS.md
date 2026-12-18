# Agentic Playwright QA — правила проекта

UI-тесты MetaTrader: Python 3.14 (`.venv`), синхронный Playwright, pytest и Page Object Model.
Версии зависимостей закреплены в `requirements.txt`.

- `pages/`, `tests/`, `data/nvda/` — QA Framework. UI-тесты запускаются отдельно от Harness.
- `agents/tools/`, `agents/tests/`, `agents/evals/`, `.kimi-code/` — Agent Harness.
- `data/checklists/` — канонические чек-листы. `data/runs/<run-id>/` — локальные артефакты.
- Команды установки и запуска см. в [README.md](README.md). Карта проекта и операции с runner — в [GUIDE.md](GUIDE.md).

## Правила написания тестов

Предпочитай локаторы в таком порядке: `get_by_role(..., name=...)`, `get_by_label(...)`,
`get_by_text(...)` или `get_by_placeholder(...)`, семантический CSS, структурный CSS.
Структурный CSS и XPath требуют комментария с обоснованием.

Используй web-first ожидания по видимым элементам или наблюдаемому состоянию.
В новых фикстурах и инструментах анализа `networkidle` не используй.
В тесте проверяй один сценарий без `if` и `try/except`. В POM `try/except` допустим для оборачивания в `AssertionError`.
Проверяй текст, видимость, URL и title. CSS-классы, HTML-структуру и внутренние атрибуты не проверяй.

Каждый тест получает отдельный `Page` и проходит самостоятельно в любом порядке.
Фикстура регистрирует `_pages[request.node.nodeid] = page` и удаляет запись в `finally`.
Следуй паттерну `_open_page` из `tests/nvda/conftest.py`.
Браузер выбирай через `--browser chromium|firefox|webkit`. Headless запускай через `-o addopts=`.
`slow_mo: 1300` в корневом `conftest.py` используется для демонстрации.

При падении используй лог, скриншот из `_pages` и повторный целевой прогон.
Для диагностики можно временно добавить `--tracing=retain-on-failure`.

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
дополнительно блокируется хуком `.kimi-code/hooks/pre_write_guard.py` — попроси пользователя
внести правку самостоятельно или явно подтвердить снятие защиты.

## Хуки Kimi Code

`pre_write_guard.py` блокирует `Edit` и `Write` для четырёх корневых файлов из предыдущего раздела.
`post_write_lint.py` после `Edit` и `Write` проверяет Python в `pages/`, `tests/`, `agents/` и `.kimi-code/`.
Проверки включают Ruff, длину строк и запрещённые паттерны, в том числе голый `expect` и `assert` в POM.
Для `.kimi-code/**.md`, `data/checklists/**.json` и `AGENTS.md` применяется проверка длины строк.
Линт передаёт замечания агенту после записи. Регистрация и обновление путей описаны в [GUIDE.md](GUIDE.md).

## Правила Agent Harness

- Запускай Kimi через `python agents/tools/launch_kimi.py`. Используй режим Ask When Needed.
  При запросе разрешений для pytest, Ruff и записи файлов согласуй «Approve for this session».
- Выбирай workflow по задаче. Для Create Tests следуй `status`, `agent-start` и `advance` в runner.
- Вызывай субагентов последовательно. Продвигай запуск после соответствующего Quality Gate A–D.
- Передавай контекст между агентами только через файлы текущего запуска в `data/runs/<run-id>/`.
  Пробы и их вывод сохраняй в `scratch/` своей фазы.
- В Create Tests жди явного утверждения чек-листа пользователем перед автоматизацией.
- При тайм-ауте или ошибке субагента передай результат в runner. После тайм-аута не возобновляй тот же вызов.
- Соблюдай лимит: один повтор на этап и до трёх раундов ревью, включая первый. При исчерпании лимита дай отчёт.
- В Create Tests runner публикует канонический чек-лист после одобрения reviewer и успешного pytest.
- При Extend Coverage сохраняй старые пункты канонического чек-листа и добавляй новые.
- Подтверждай результаты фактическим логом pytest. В отчёте указывай вердикт ревью, diff и доступные артефакты.

## Проверка изменений Harness

После изменений промптов, skills, хуков и `agents/tools/` запускай `agents/tests/` (уровни 1–2).
После реального сквозного запуска сверяй его артефакты по соответствующей спецификации в `agents/evals/` (уровень 3).
Команды регрессий и сверки приведены в [GUIDE.md](GUIDE.md).
