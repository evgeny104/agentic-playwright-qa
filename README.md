# Agentic Playwright QA

Проект помогает создавать браузерные автотесты для выбранных страниц [MetaTrader](https://www.metatrader.com/).
Передайте Kimi URL страницы и опишите, что нужно проверить. Готовые тесты запускаются через Pytest и Playwright
без Kimi. Код организован по Page Object Model.

## Как Kimi запускает этот проект

Лаунчер запускает Kimi из корня репозитория с агентом `qa-orchestrator` из `.kimi-code/agents/`.
Агенты анализируют страницу и предлагают чек-лист. После вашего утверждения они пишут тесты
и проводят независимое ревью.
Python Runner управляет этапами, проверяет Quality Gates и запускает целевой pytest.

QA Framework находится в `pages/` и `tests/`, Agent Harness — в `.kimi-code/`.
Подробнее о структуре и рабочих сценариях — в [GUIDE.md](GUIDE.md). Правила проекта — в [AGENTS.md](AGENTS.md).

## Установка на Windows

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

## Запуск Kimi

Для агентного режима нужны Git и `kimi` в `PATH`.
[Установка Kimi Code CLI](https://moonshotai.github.io/kimi-code/en/guides/getting-started).

```powershell
kimi login
.\.venv\Scripts\python.exe .kimi-code/hooks/install.py
.\.venv\Scripts\python.exe .kimi-code/harness/tools/launch_kimi.py
```

Пример запроса в Kimi:

```text
https://www.metatrader.com/en/symbols/nasdaq/nvda/statistics
Добавь тест: после переключения Annual → Quarterly таблица показывает квартальные периоды.
```

## Запуск тестов

Все UI-тесты без окна браузера:

```powershell
.\.venv\Scripts\python.exe -m pytest -o addopts= tests/
```

Только тесты NVDA:

```powershell
.\.venv\Scripts\python.exe -m pytest .\tests\nvda -v
```

## Отчёт Allure

При установленном Allure CLI и Java pytest сохраняет готовый HTML в `reports/<дата_и_время>/allure-report`,
в том числе при падении тестов. Подставьте имя папки из строки «Allure-отчёт» в выводе pytest.
[Установка Allure для Windows](https://allurereport.org/docs/v2/install-for-windows/).

```powershell
allure open '.\reports\2026-12-18_17-34-23\allure-report'
```

![Отчёт Allure по TSLA Statistics с шагами, URL запроса и HTTP-статусом](docs/allure-tsla-statistics.png)
