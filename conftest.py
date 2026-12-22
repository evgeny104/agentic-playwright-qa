import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

import allure
import allure_commons
import pytest
from allure_commons.logger import AllureFileLogger
from playwright.sync_api import Frame, Page, Response

from pages.nvda.symbol_page import NvdaSymbolPage
from pages.search import HomePage
from screenshot_store import _pages

_ALLURE_RUN = pytest.StashKey[Path]()
_RUN_TIME_FORMAT = "%Y-%m-%d_%H-%M-%S"
_TEST_SET_FILE = ".test-set"


def _new_allure_run(reports: Path) -> Path:
    reports.mkdir(parents=True, exist_ok=True)
    started = datetime.now().replace(microsecond=0)
    while True:
        run = reports / started.strftime(_RUN_TIME_FORMAT)
        try:
            run.mkdir()
        except FileExistsError:
            started += timedelta(seconds=1)
        else:
            return run


def _allure_message(config: pytest.Config, message: str) -> None:
    terminal = config.pluginmanager.getplugin("terminalreporter")
    if terminal is None:
        print(message, file=sys.stderr)
    else:
        terminal.write_line(message)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--allure-html", action="store_true", help="Собрать HTML-отчёт Allure после запуска")


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    if config.option.collectonly or not hasattr(config.option, "allure_report_dir"):
        return
    try:
        run = _new_allure_run(config.rootpath / "reports")
        results = run / "allure-results"
        results.mkdir()
        explicit_dir = config.option.allure_report_dir
        if not explicit_dir:
            config.option.allure_report_dir = str(results)
        elif Path(explicit_dir).resolve() != results.resolve():
            # Сохраняем явный --alluredir и параллельно ведём чистые результаты текущего запуска.
            logger = AllureFileLogger(results)
            allure_commons.plugin_manager.register(logger)
            config.add_cleanup(lambda: allure_commons.plugin_manager.unregister(logger))
        config.stash[_ALLURE_RUN] = run
    except OSError as exc:
        _allure_message(config, f"Allure: не удалось создать каталог запуска: {exc}")


def _restore_allure_history(run: Path, test_set: str) -> None:
    for previous in sorted(run.parent.iterdir(), reverse=True):
        if previous.name >= run.name:
            continue
        report = previous / "allure-report"
        marker = report / _TEST_SET_FILE
        history = report / "history"
        if history.is_dir() and marker.is_file() and marker.read_text(encoding="ascii").strip() == test_set:
            shutil.copytree(history, run / "allure-results" / "history")
            return


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    config = session.config
    run = config.stash.get(_ALLURE_RUN, None)
    if run is None:
        return
    if not config.getoption("--allure-html"):
        _allure_message(config, f"Allure-результаты: {run / 'allure-results'}")
        return
    cli = shutil.which("allure")
    if cli is None:
        _allure_message(config, f"Allure CLI не найден в PATH. Результаты сохранены: {run / 'allure-results'}")
        return

    test_set = None
    if session.items and exitstatus in (pytest.ExitCode.OK, pytest.ExitCode.TESTS_FAILED):
        nodeids = "\0".join(sorted(item.nodeid for item in session.items))
        test_set = sha256(nodeids.encode("utf-8")).hexdigest()
        try:
            _restore_allure_history(run, test_set)
        except (OSError, UnicodeError) as exc:
            _allure_message(config, f"Allure: не удалось добавить историю: {exc}")

    report = run / "allure-report"
    try:
        subprocess.run(
            [cli, "generate", "allure-results", "-o", "allure-report"],
            cwd=run,
            env={**os.environ, "ALLURE_NO_ANALYTICS": "1"},
            check=True,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=120,
        )
        index = report / "index.html"
        if not index.is_file():
            raise OSError("Allure CLI не создал index.html")
        if test_set is not None:
            (report / _TEST_SET_FILE).write_text(test_set + "\n", encoding="ascii")
    except (OSError, subprocess.SubprocessError) as exc:
        detail = getattr(exc, "stderr", None) or str(exc)
        _allure_message(config, f"Allure: не удалось сохранить HTML-отчёт в {run}: {detail.strip()}")
    else:
        _allure_message(config, f"Allure-отчёт: {index}")


@pytest.fixture
def page(page: Page):
    response_url = None

    def attach_navigation(response: Response) -> None:
        nonlocal response_url
        request = response.request
        if not request.is_navigation_request() or response.frame != page.main_frame:
            return
        if response.status in (301, 302, 303, 307, 308) and response.headers.get("location"):
            return

        initial_request = request
        while initial_request.redirected_from is not None:
            initial_request = initial_request.redirected_from
        response_url = response.url
        allure.attach(
            f"URL запроса: {initial_request.url}\nИтоговый URL: {response.url}\nHTTP-статус: {response.status}",
            name=f"{initial_request.method} {response.url} — HTTP {response.status}",
            attachment_type=allure.attachment_type.TEXT,
        )

    def attach_frame_url(frame: Frame) -> None:
        nonlocal response_url
        if frame != page.main_frame:
            return
        # При переходе внутри документа браузер меняет URL без нового ответа на навигацию.
        if frame.url != response_url:
            allure.attach(frame.url, name=f"Адрес страницы: {frame.url}", attachment_type=allure.attachment_type.TEXT)
        response_url = None

    page.on("response", attach_navigation)
    page.on("framenavigated", attach_frame_url)
    try:
        yield page
    finally:
        page.remove_listener("response", attach_navigation)
        page.remove_listener("framenavigated", attach_frame_url)


@pytest.fixture
def home(page: Page, request) -> HomePage:
    _pages[request.node.nodeid] = page
    url = "https://www.metatrader.com/"
    with allure.step(f"Открываем главную страницу MetaTrader: {url}"):
        page.goto(url)
    yield HomePage(page)
    _pages.pop(request.node.nodeid, None)


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {
        **browser_context_args,
        "locale": "en-US",
    }


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    return {
        **browser_type_launch_args,
        "slow_mo": 1300,
    }


@pytest.fixture
def nvda_page(page: Page, request) -> NvdaSymbolPage:
    _pages.setdefault(request.node.nodeid, page)
    yield NvdaSymbolPage(page)


def pytest_runtest_logreport(report):
    if report.when == "call" and report.failed:
        page = _pages.get(report.nodeid)
        if page:
            allure.attach(
                page.screenshot(full_page=True),
                name="Screenshot on failure",
                attachment_type=allure.attachment_type.PNG,
            )
