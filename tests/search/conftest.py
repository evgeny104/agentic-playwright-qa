import allure
import pytest
from playwright.sync_api import Page

from pages.search.search_page import SearchPage
from screenshot_store import _pages


@pytest.fixture
def search_page(page: Page, request) -> SearchPage:
    _pages[request.node.nodeid] = page
    url = "https://www.metatrader.com/"
    try:
        with allure.step(f"Открываем главную страницу MetaTrader: {url}"):
            page.goto(url)
        yield SearchPage(page)
    finally:
        _pages.pop(request.node.nodeid, None)
