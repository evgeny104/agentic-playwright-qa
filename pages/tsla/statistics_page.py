"""Page Object вкладки Statistics акции TSLA (https://www.metatrader.com/en/symbols/nasdaq/tsla/statistics).

DOM-заметки (проверено 2026-12-17):
- h1 содержит точный текст «TSLA» (symbol_heading наследуется из TslaBasePage)
- ссылка вкладки в навигации имеет доступное имя «Statistics» (CSS text-transform не меняет ARIA-имя)
- блок статистики — <section class="financials"> без доступного имени, поэтому CSS по семантическому тегу
- заголовок «Financials» — h2 внутри section.financials; остальные 6 подписей (.title) — div без ARIA-роли
"""
import re

import allure
from playwright.sync_api import Locator

from pages.tsla.tsla_page import TslaBasePage

FINANCIAL_SECTION_LABELS = (
    "Financials",
    "Key stats",
    "Valuation ratios",
    "Profitability ratios",
    "Liquidity ratios",
    "Solvency ratios",
    "Per share metrics",
)


class TslaStatisticsPage(TslaBasePage):
    URL = TslaBasePage.BASE_URL + "/statistics"
    # TSLA-STATISTICS-001 проверяет точный итоговый URL вкладки.
    _URL_PATTERN = re.compile(rf"^{re.escape(URL)}$")
    PAGE_TITLE = "Tesla Inc — Financial Statistics (NASDAQ:TSLA) | MetaTrader"

    # Locators

    @property
    def financials_section(self) -> Locator:
        # Секция без aria-label/роли region — семантический тег <section> с классом блока
        return self.page.locator("section.financials")

    @property
    def financials_heading(self) -> Locator:
        return self.financials_section.get_by_role("heading", name="Financials", exact=True)

    def financial_section_label(self, label: str) -> Locator:
        # Подписи разделов (.title) — div без ARIA-роли (кроме h2 «Financials»); точный текст внутри секции
        return self.financials_section.get_by_text(label, exact=True)

    # Actions

    @allure.step("Проверяем страницу Statistics TSLA")
    def should_be_opened(self) -> None:
        with allure.step("Страница загружена: заголовок h1 с тикером TSLA виден"):
            self._expect_visible(self.symbol_heading, description="заголовок h1 с тикером TSLA")
        with allure.step("Итоговый URL совпадает с прямым URL Statistics без редиректа"):
            self._expect_url(self._URL_PATTERN, description=self.URL)
        with allure.step("Title страницы соответствует Financial Statistics TSLA"):
            self._expect_page_title(self.PAGE_TITLE, description=self.PAGE_TITLE)
        with allure.step("Вкладка «Statistics» видна в навигации тикера"):
            self._expect_visible(
                self.tab_link("Statistics"),
                description="ссылка вкладки «Statistics» в навигации тикера",
            )

    @allure.step("Проверяем заголовок страницы 'TSLA'")
    def assert_symbol_heading_visible(self) -> None:
        with allure.step("Heading h1 с текстом «TSLA» виден на странице"):
            self._expect_visible(self.symbol_heading, description="заголовок h1 с тикером TSLA")
            self._expect_text(self.symbol_heading, "TSLA", description="текст заголовка h1")

    @allure.step("Проверяем заголовок Financials и подписи всех разделов статистики")
    def assert_statistics_sections_visible(self) -> None:
        with allure.step("Страница загружена: заголовок h1 с тикером TSLA виден"):
            self._expect_visible(self.symbol_heading, description="заголовок h1 с тикером TSLA")
        with allure.step("Заголовок «Financials» виден в блоке статистики"):
            self._expect_visible(self.financials_heading, description="заголовок «Financials»")
        for label in FINANCIAL_SECTION_LABELS:
            with allure.step(f"Подпись раздела «{label}» видна в section.financials"):
                self._expect_visible(
                    self.financial_section_label(label),
                    description=f"подпись раздела «{label}» в section.financials",
                )
