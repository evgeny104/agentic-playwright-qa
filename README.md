# Agentic Playwright QA

## Как Kimi запускает этот проект

Скрипт [`launch_kimi.py`](agents/tools/launch_kimi.py) определяет корень репозитория по своему пути
и запускает Kimi в этом каталоге. При старте новой сессии он передаёт `--agent qa-orchestrator`.
Kimi находит `qa-orchestrator` среди агентов проекта в `.kimi-code/agents/` и читает инструкции `AGENTS.md`.

1. Передайте оркестратору URL страницы и задачу.
   Например, для `https://www.metatrader.com/en/symbols/nasdaq/nvda/statistics` цель — NVDA Statistics.
2. В цикле Create Tests сначала `page-analyst` изучает страницу, затем `test-designer` готовит чек-лист.
   После вашего утверждения `test-automator` пишет тесты, а `test-reviewer` проводит независимое ревью.
3. После одобрения на ревью Runner выбирает файл по шаблону `tests/<ticker>/test_<tab>.py`.
   Для NVDA Statistics он передаёт pytest файл [`tests/nvda/test_statistics.py`](tests/nvda/test_statistics.py).
4. Pytest запускает фикстуру `nvda_statistics` перед каждым тестом файла. Фикстура открывает страницу,
   затем тест выполняет свою проверку, например ищет финансовую метрику в таблице.

## О проекте

Проект для разработки и запуска браузерных автотестов сайта [MetaTrader](https://www.metatrader.com/).
Он проверяет поиск и страницы инструментов AAPL, NVDA и TSLA.

## Какие задачи решает проект

- Запускает UI-тесты локально через pytest и Playwright независимо от Kimi.
- Помогает создавать и расширять покрытие по чек-листу, который пользователь утверждает до автоматизации.
- Связывает сценарии с автотестами и проверяет изменения через Quality Gates, независимое ревью и pytest.
- Формирует Allure-отчёты с шагами, URL, HTTP-статусами и скриншотами при падении.

Фрагмент Allure-отчёта для TSLA Statistics с описанием сценария, URL запроса, HTTP-статусом и шагами проверки.

![Отчёт Allure по TSLA Statistics](docs/allure-tsla-statistics.png)

## Технологический стек

- Python 3.14, pytest и pytest-playwright.
- Playwright 1.61 (синхронный API) и Page Object Model.
- Allure Report для отчётности, Kimi Code CLI для агентного контура и Ruff для линтинга.

## Архитектура

| Контур | Каталоги | Назначение |
| --- | --- | --- |
| QA Framework | `pages/`, `tests/`, `data/nvda/` | Page Objects, UI-тесты и тестовые данные |
| Agent Harness | `agents/`, `.kimi-code/` | Оркестрация, настройки Kimi и контроль качества |

Канонические чек-листы хранятся в `data/checklists/`, артефакты запусков — в `data/runs/`.
Подробное дерево проекта приведено в [GUIDE.md](GUIDE.md). Обязательные правила собраны в [AGENTS.md](AGENTS.md).

## Установка и окружение

Установите Python 3.14 с командой `py` и Git. В PowerShell клонируйте репозиторий:

```powershell
git clone https://github.com/evgeny104/agentic-playwright-qa.git
cd agentic-playwright-qa
```

Для установки QA Framework выполните блок целиком из корня проекта:

```powershell
& {
    py -3.14 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось создать виртуальное окружение' }
    $projectPython = '.\.venv\Scripts\python.exe'
    & $projectPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось установить зависимости' }
    & $projectPython -m playwright install chromium
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось установить Chromium' }
}
```

Команды ниже вызывают Python из `.venv` напрямую. Если выполнили `.\.venv\Scripts\Activate.ps1`,
можно использовать короткую команду `python`.

## Настройка Kimi и запуск агентной системы

Для агентного режима нужны Git и `kimi` в `PATH`.
[Установка Kimi Code CLI](https://moonshotai.github.io/kimi-code/en/guides/getting-started).

```powershell
kimi login
.\.venv\Scripts\python.exe .kimi-code/hooks/install.py
.\.venv\Scripts\python.exe agents/tools/launch_kimi.py
```

## Запуск тестов и отчёт Allure

Запустите UI-тесты без окна браузера:

```powershell
.\.venv\Scripts\python.exe -m pytest -o addopts= tests/
```

Для HTML-отчёта установите Allure Report CLI и настройте Java.
[Установка Allure для Windows](https://allurereport.org/docs/v2/install-for-windows/).

Pytest сохраняет результаты в `reports/YYYY-MM-DD_HH-mm-ss/allure-results`. При доступном Allure CLI
рядом создаётся `allure-report`, а путь к нему выводится в терминале.

Чтобы запустить все тесты NVDA, выполните:

```powershell
.\.venv\Scripts\python.exe -m pytest .\tests\nvda -v
```

Для просмотра отчёта подставьте дату и время из строки «Allure-отчёт» в выводе pytest:

```powershell
allure open '.\reports\2026-12-18_17-34-23\allure-report'
```
