import re

import allure
from playwright.sync_api import Locator

from pages.search.home_page import HomePage


class SearchPage(HomePage):

    # Locators

    @property
    def _dropdown_items(self) -> Locator:
        # Элементы дропдауна не имеют уникальной роли или aria-метки;
        # каждый пункт — ссылка с классом item внутри списка под строкой поиска.
        return self.page.locator("header form div.list a.item")

    def dropdown_item(self, text: str) -> Locator:
        return self._dropdown_items.filter(has_text=text).first

    @property
    def no_results_message(self) -> Locator:
        return self.page.get_by_text("Nothing found for your request", exact=True)

    # Actions

    @allure.step("Вводим '{query}' в строку поиска")
    def type_search_query(self, query: str) -> None:
        self.search_input.fill(query)

    @allure.step("Проверяем видимость подсказки '{text}'")
    def assert_suggestion_visible(self, text: str, timeout: int = 10000) -> None:
        self._expect_visible(
            self.dropdown_item(text),
            description=f"подсказка «{text}»",
            timeout=timeout,
        )

    @allure.step("Выбираем подсказку '{text}' для запроса '{query}'")
    def select_suggestion(self, query: str, text: str) -> None:
        self.type_search_query(query)
        self.assert_suggestion_visible(text)
        with allure.step(f"Кликаем по подсказке '{text}'"):
            self.dropdown_item(text).click()

    @allure.step("Отправляем поиск запроса '{query}' клавишей Enter")
    def submit_search(self, query: str) -> None:
        self.type_search_query(query)
        with allure.step("Нажимаем Enter"):
            self.page.keyboard.press("Enter")

    @allure.step("Проверяем сообщение об отсутствии результатов")
    def assert_no_results_message_visible(self, timeout: int = 10000) -> None:
        self._expect_visible(
            self.no_results_message,
            description="сообщение 'Nothing found for your request'",
            timeout=timeout,
        )

    @allure.step("Проверяем, что title страницы содержит NVDA или NVIDIA")
    def assert_page_title_contains_nvda(self) -> None:
        self._expect_page_title(
            re.compile(r"NVDA|NVIDIA", re.IGNORECASE),
            description="title содержит NVDA или NVIDIA",
        )
