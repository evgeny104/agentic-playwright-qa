# Agentic Playwright QA

## Запустить Kimi

Команды выполняются в PowerShell из корня репозитория. Нужны Python 3.14, Git и Kimi Code CLI в PATH.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
kimi login
.\.venv\Scripts\python.exe .kimi-code/hooks/install.py
.\.venv\Scripts\python.exe .kimi-code/harness/tools/launch_kimi.py -- --yolo
```

Лаунчер открывает QA-оркестратора в режиме Ask When Needed. Передайте ему URL и ожидаемое поведение.

## Воспроизвести тесты

В Chromium без окна браузера:

```powershell
.\.venv\Scripts\python.exe -m pytest -o addopts= --browser chromium tests/
```

Только демонстрационный набор Search:

```powershell
.\.venv\Scripts\python.exe -m pytest -o addopts= --browser chromium tests/search/test_search.py
```

## Открыть отчёт Allure

При наличии Allure CLI и Java pytest сохраняет HTML и печатает путь к нему в строке «Allure-отчёт».
Подставьте папку нужного прогона:

```powershell
allure open './reports/<дата_и_время>/allure-report'
```
