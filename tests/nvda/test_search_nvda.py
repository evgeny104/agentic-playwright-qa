import pytest
from pages.search import HomePage
from pages.nvda.symbol_page import NvdaSymbolPage
import allure


@pytest.mark.parametrize(
    "query", ["NVDA", "nvda"], ids=["upper", "lower"])
@allure.title("Поиск NVDA через подсказки: {query}")
@allure.description("Вводим тикер в заданном регистре и выбираем подсказку. Ожидаем открытие страницы NVDA.")
def test_search_via_dropdown(home: HomePage, nvda_page: NvdaSymbolPage, query):
    home.search(query)
    nvda_page.should_be_opened()

@pytest.mark.parametrize("query", ["Nvidia", "nvidia"], ids=["Nvidia", "nvidia"])
@allure.title("Поиск NVDA клавишей Enter: {query}")
@allure.description("Ищем компанию по названию через Enter и открываем первый результат. Ожидаем страницу NVDA.")
def test_search_via_enter(home: HomePage, nvda_page: NvdaSymbolPage, query) -> None:
    home.search(query, submit_with_enter=True)
    home.open_first_result(query)
    nvda_page.should_be_opened()

