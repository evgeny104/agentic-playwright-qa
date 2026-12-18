import re

import allure
from playwright.sync_api import Locator

from pages.nvda.nvda_page import NvdaBasePage

FINANCIAL_SECTION_LABELS = (
    "Financials",
    "Key stats",
    "Valuation ratios",
    "Profitability ratios",
    "Liquidity ratios",
    "Solvency ratios",
    "Per share metrics",
)


class NvdaStatisticsPage(NvdaBasePage):
    URL = f"{NvdaBasePage.BASE_URL}/statistics"
    _URL_PATTERN = re.compile(r"/nasdaq/nvda/statistics")
    PAGE_TITLE = "NVIDIA Corporation — Financial Statistics (NASDAQ:NVDA) | MetaTrader"

    # Locators — структура: section.financials > div.table > label.row > span.cell

    @property
    def financials_section(self) -> Locator:
        return self.page.locator("section.financials")

    @property
    def financials_heading(self) -> Locator:
        return self.financials_section.get_by_role(
            "heading", name="Financials", exact=True
        )

    def financial_section_label(self, label: str) -> Locator:
        return self.financials_section.get_by_text(label, exact=True)

    @property
    def stats_table(self) -> Locator:
        return self.page.locator("div.table").filter(
            has_text="Price to earnings ratio"
        ).first

    @property
    def header_row(self) -> Locator:
        # span.row.header — заголовочная строка с годами (как в Statement)
        return self.page.locator("span.row.header")

    def metric_row(self, label: str) -> Locator:
        return self.page.locator("label.row").filter(has_text=label).first

    def metric_current_value(self, label: str) -> Locator:
        # span.cell.last = актуальное значение колонки Current
        return self.metric_row(label).locator("span.cell.last")

    def period_button(self, name: str) -> Locator:
        return self.page.get_by_role("button", name=name, exact=True)

    # Actions

    @allure.step("Проверяем страницу Statistics NVDA")
    def should_be_opened(self) -> None:
        with allure.step("URL содержит /nasdaq/nvda/statistics"):
            self._expect_url(self._URL_PATTERN, description="/nasdaq/nvda/statistics")
        with allure.step("Таблица с мультипликаторами видна"):
            self._expect_visible(
                self.stats_table,
                description="таблица мультипликаторов на странице Statistics",
            )

    @allure.step("Проверяем title страницы NVDA Statistics")
    def assert_page_title(self) -> None:
        self._expect_page_title(self.PAGE_TITLE, description=self.PAGE_TITLE)

    @allure.step("Проверяем заголовки NVDA и Financials")
    def assert_symbol_and_financials_heading_visible(self) -> None:
        with allure.step("Heading h1 с текстом «NVDA» виден"):
            self._expect_visible(
                self.symbol_heading,
                description="заголовок h1 с тикером NVDA",
            )
        with allure.step("Heading h2 с текстом «Financials» виден"):
            self._expect_visible(
                self.financials_heading,
                description="заголовок «Financials»",
            )

    @allure.step("Проверяем навигацию по вкладкам символа")
    def assert_navigation_tabs_visible(self) -> None:
        self.assert_all_tabs_visible()
        self.assert_active_tab("Statistics")

    @allure.step("Проверяем разделы статистики")
    def assert_statistics_sections_visible(self) -> None:
        with allure.step("Заголовок «Financials» виден"):
            self._expect_visible(
                self.financials_heading,
                description="заголовок «Financials»",
            )
        for label in FINANCIAL_SECTION_LABELS[1:]:
            with allure.step(f"Подпись раздела «{label}» видна"):
                self._expect_visible(
                    self.financial_section_label(label),
                    description=f"подпись раздела «{label}»",
                )

    @allure.step("Проверяем переключатель периодичности по умолчанию")
    def assert_period_switch_default_annual(self) -> None:
        annual = self.period_button("Annual")
        quarterly = self.period_button("Quarterly")
        with allure.step("Кнопка «Annual» видна, доступна и активна"):
            self._expect_visible(
                annual, description="кнопка периодичности «Annual»"
            )
            self._expect_enabled(
                annual, description="кнопка периодичности «Annual»"
            )
            self._expect_attribute(
                annual, "aria-pressed", "true",
                description="кнопка «Annual» aria-pressed",
            )
        with allure.step("Кнопка «Quarterly» видна, доступна и не активна"):
            self._expect_visible(
                quarterly, description="кнопка периодичности «Quarterly»"
            )
            self._expect_enabled(
                quarterly, description="кнопка периодичности «Quarterly»"
            )
            self._expect_attribute(
                quarterly, "aria-pressed", "false",
                description="кнопка «Quarterly» aria-pressed",
            )

    @allure.step("Переключаем периодичность на '{period}'")
    def select_period(self, period: str) -> None:
        self.period_button(period).click()

    @allure.step("Проверяем активный период '{period}'")
    def assert_period_active(self, period: str) -> None:
        self._expect_attribute(
            self.period_button(period), "aria-pressed", "true",
            description=f"кнопка «{period}» aria-pressed",
        )

    @allure.step("Проверяем переключение периодичности на Quarterly")
    def assert_period_switch_to_quarterly(self) -> None:
        quarterly = self.period_button("Quarterly")
        annual = self.period_button("Annual")
        self.select_period("Quarterly")
        self._expect_attribute(
            quarterly, "aria-pressed", "true",
            description="кнопка «Quarterly» aria-pressed",
            timeout=15000,
        )
        self._expect_attribute(
            annual, "aria-pressed", "false",
            description="кнопка «Annual» aria-pressed",
        )
        self._expect_visible(
            self.stats_table,
            description="таблица financials после переключения",
        )

    @allure.step("Проверяем присутствие метрик в таблице")
    def assert_metrics_present(self, *labels: str) -> None:
        for label in labels:
            with allure.step(f"Строка '{label}' видна в таблице"):
                self._expect_visible(
                    self.metric_row(label),
                    description=f"строка «{label}» в таблице Statistics",
                )

    @allure.step("Проверяем заголовок таблицы содержит граничные колонки")
    def assert_header_has_years(self) -> None:
        with allure.step("Колонка 'Value' видна"):
            self._expect_contains_text(
                self.header_row, "Value",
                description="заголовок таблицы Statistics",
            )
        with allure.step("Колонка 'Current' видна (верхняя граница)"):
            self._expect_contains_text(
                self.header_row, "Current",
                description="заголовок таблицы Statistics",
            )

    def _metric_current_raw(self, label: str) -> str:
        with allure.step(f"Читаем текущее значение для '{label}'"):
            cell = self.metric_current_value(label)
            self._expect_visible(
                cell, description=f"ячейка Current для «{label}»"
            )
            return cell.inner_text().strip()

    @allure.step("Проверяем, что Current для '{label}' — положительное число")
    def assert_metric_current_positive_number(self, label: str) -> None:
        self._expect_numeric_gt(
            self._metric_current_raw(label), 0,
            description=f"Current «{label}»",
        )

    @allure.step(
        "Проверяем, что Current для '{label}' в диапазоне ({min_value}, {max_value})"
    )
    def assert_metric_current_in_range(
        self, label: str, min_value: float, max_value: float
    ) -> None:
        self._expect_numeric_in_range(
            self._metric_current_raw(label), min_value, max_value,
            description=f"Current «{label}»",
        )

    @allure.step("Проверяем, что Current для '{label}' отсутствует ('—')")
    def assert_metric_current_is_missing(self, label: str) -> None:
        self._expect_numeric_missing(
            self._metric_current_raw(label),
            description=f"Current «{label}»",
        )
