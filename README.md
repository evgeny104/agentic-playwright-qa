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

Из корня проекта активируйте виртуальное окружение и запустите набор Search. Окно Chromium будет видно.

```powershell
.\.venv\Scripts\Activate.ps1

Воспроизвести тесты pytest:
python -m pytest tests/search/test_search.py
```

## Открыть отчёт Allure

Нужны Allure CLI и Java. После ручного запуска pytest печатает путь к `allure-results`.
Для нового прогона подставьте имя его папки вместо `<дата_и_время>`, соберите HTML и откройте его:

## powershell
Собрать allure-report по результатам выполнения pytest.
```
$run = './reports/<дата_и_время>'
allure generate "$run/allure-results" -o "$run/allure-report"
allure open "$run/allure-report"
```

## powershell
Если `allure-report` уже есть, достаточно открыть его. 
Например, для готового локального отчёта Search:

```
Открыть allure Search демо-------------->
allure open './reports/2026-12-22_14-06-29/allure-report'

Открыть all allure -------------->
allure open './reports/2026-12-22_14-27-53/allure-report'
```

