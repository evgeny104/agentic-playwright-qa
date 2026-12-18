import allure
from playwright.sync_api import expect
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
