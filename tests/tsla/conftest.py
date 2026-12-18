import allure
import pytest
from playwright.sync_api import Page

from pages.tsla.overview_page import TslaOverviewPage
from pages.tsla.statistics_page import TslaStatisticsPage
from screenshot_store import _pages


def _open_page(page: Page, request, page_object_cls, step_title: str):
    """Общая механика: регистрация страницы для screenshot-хука + goto под allure.step.

    Утечка _pages невозможна даже при падении goto — pop выполняется в finally.
    networkidle не ждём: фоновые запросы котировок не дают ему наступить.
    """
    _pages[request.node.nodeid] = page
    try:
        url = page_object_cls.URL
        with allure.step(f"{step_title}: {url}"):
            page.goto(url)
        yield page_object_cls(page)
    finally:
        _pages.pop(request.node.nodeid, None)


@pytest.fixture
def tsla_overview(page: Page, request) -> TslaOverviewPage:
    yield from _open_page(page, request, TslaOverviewPage, "Открываем вкладку Overview TSLA")


@pytest.fixture
def tsla_statistics(page: Page, request) -> TslaStatisticsPage:
    yield from _open_page(page, request, TslaStatisticsPage, "Открываем вкладку Statistics TSLA")
