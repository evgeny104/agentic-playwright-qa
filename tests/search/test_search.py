import allure
from playwright.sync_api import expect

from pages.nvda.symbol_page import NvdaSymbolPage
from pages.search import HomePage


@allure.title("Поисковая строка видна на главной странице")
@allure.description("На главной странице MetaTrader поле поиска видно без дополнительных действий.")
def test_search_input_is_visible(home: HomePage):
    with allure.step("Проверяем, что поле поиска видно"):
        expect(home.search_input).to_be_visible()


@allure.title("Нажатие '/' фокусирует поисковую строку")
@allure.description("На главной странице нажимаем «/». Фокус должен перейти в поле поиска.")
def test_search_opens_with_slash_key(home: HomePage):
    with allure.step("Нажимаем клавишу «/»"):
        home.page.keyboard.press("/")
    with allure.step("Проверяем фокус в поле поиска"):
        expect(home.search_input).to_be_focused()


@allure.title("При вводе запроса появляются подсказки")
@allure.description("Вводим «alp» в поиск. Проверяем, что появляется хотя бы одна подсказка.")
def test_search_dropdown_appears(home: HomePage):
    with allure.step("Вводим «alp» в поле поиска"):
        home.search_input.fill("alp")
    with allure.step("Проверяем видимость первой подсказки"):
        expect(home.first_dropdown_item).to_be_visible()


@allure.title("Поиск с префиксом $NVDA показывает дропдаун")
@allure.description("Вводим «$NVDA» в поиск. Проверяем, что появляется хотя бы одна подсказка.")
def test_search_by_symbol_prefix(home: HomePage):
    with allure.step("Вводим «$NVDA» в поле поиска"):
        home.search_input.fill("$NVDA")
    with allure.step("Проверяем видимость первой подсказки"):
        expect(home.first_dropdown_item).to_be_visible()


@allure.feature("Поиск")
class TestSearchNVDA:
    @allure.title("Подсказка 'NVDA (NASDAQ): NVIDIA Corporation' при вводе 'NVDA'")
    @allure.description(
        "Вводим точный тикер 'NVDA' в поисковую строку. "
        "Среди подсказок должен быть NASDAQ-результат с полным названием."
    )
    @allure.label("checklist_id", "SEARCH-SEARCH-001")
    def test_nvda_exact_suggestion(self, search_page):
        with allure.step("Вводим 'NVDA' в поле поиска"):
            search_page.type_search_query("NVDA")
        with allure.step("Проверяем наличие точной подсказки"):
            search_page.assert_suggestion_visible("NVDA (NASDAQ): NVIDIA Corporation")

    @allure.title("Подсказка '$NVDA - NVIDIA Corporation' при вводе '$NVDA'")
    @allure.description(
        "Вводим '$NVDA' в поисковую строку. "
        "Среди подсказок должен быть вариант с префиксом $."
    )
    @allure.label("checklist_id", "SEARCH-SEARCH-002")
    def test_nvda_prefixed_suggestion(self, search_page):
        with allure.step("Вводим '$NVDA' в поле поиска"):
            search_page.type_search_query("$NVDA")
        with allure.step("Проверяем наличие подсказки с префиксом $"):
            search_page.assert_suggestion_visible("$NVDA - NVIDIA Corporation")

    @allure.title("Клик по точной подсказке NVDA открывает страницу инструмента")
    @allure.description(
        "Кликаем по подсказке 'NVDA (NASDAQ): NVIDIA Corporation' и проверяем, "
        "что открылась страница символа NVDA."
    )
    @allure.label("checklist_id", "SEARCH-SEARCH-003")
    def test_click_nvda_suggestion_opens_symbol_page(self, search_page):
        with allure.step("Выбираем точную подсказку NVDA"):
            search_page.select_suggestion("NVDA", "NVDA (NASDAQ): NVIDIA Corporation")
        with allure.step("Проверяем, что открылась страница NVDA"):
            NvdaSymbolPage(search_page.page).should_be_opened()
        with allure.step("Проверяем title страницы"):
            search_page.assert_page_title_contains_nvda()

    @allure.title(
        "При вводе '$NVDAZ' и нажатии Enter отображается сообщение 'Nothing found for your request'"
    )
    @allure.description(
        "Негативный сценарий: вводим несуществующий тикер '$NVDAZ' и отправляем поиск. "
        "Должно появиться сообщение об отсутствии совпадений."
    )
    @allure.label("checklist_id", "SEARCH-SEARCH-004")
    def test_no_results_for_invalid_symbol(self, search_page):
        with allure.step("Вводим '$NVDAZ' и отправляем поиск"):
            search_page.submit_search("$NVDAZ")
        with allure.step("Проверяем сообщение об отсутствии результатов"):
            search_page.assert_no_results_message_visible()
