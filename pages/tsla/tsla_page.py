import re

import allure
from playwright.sync_api import Locator

from pages.symbol_base_page import SymbolBasePage


class TslaBasePage(SymbolBasePage):
    BASE_URL = "https://www.metatrader.com/en/symbols/nasdaq/tsla"
    URL = BASE_URL
    _URL_PATTERN = r"/nasdaq/tsla"

    # У TSLA только 4 вкладки: Dividends отсутствует (прямой URL отдаёт 404)
    TABS = ("Overview", "Statement", "Statistics", "Documents")

    @property
    def symbol_heading(self) -> Locator:
        return self.page.get_by_role("heading", name=re.compile("TSLA", re.IGNORECASE), level=1).first

    @allure.step("Проверяем наличие всех вкладок навигации")
    def assert_all_tabs_visible(self) -> None:
        # Переопределено: обход по TABS тикера без Dividends, общий список SymbolBasePage не подходит
        for name in self.TABS:
            with allure.step(f"Вкладка '{name}' видна"):
                self._expect_visible(
                    self.tab_link(name),
                    description=f"вкладка навигации «{name}»",
                )
