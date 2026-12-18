import re

import allure
from playwright.sync_api import Locator

from pages.tsla.tsla_page import TslaBasePage

CHART_PERIODS = ("1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "5Y")
DEFAULT_CHART_PERIOD = "1Y"
NON_DEFAULT_PERIODS = ("1D", "1W", "1M", "3M", "6M", "YTD", "5Y")
RELATED_COLUMNS = ("Name", "Price", "24h %", "7d %", "Market Cap", "Last 7 Days")


class TslaOverviewPage(TslaBasePage):
    URL = TslaBasePage.BASE_URL
    _URL_PATTERN = r"/nasdaq/tsla(?:/overview)?/?(?:\?.*)?$"
    _FULL_CHART_URL_PATTERN = r"/en/chart/nasdaq/tsla"
    _DIVIDENDS_URL = TslaBasePage.BASE_URL + "/dividends"

    # Locators

    @property
    def company_name(self) -> Locator:
        # Текст «Tesla Inc» дублируется (h2 описания, новости) — берём первый (шапка)
        return self.page.get_by_text("Tesla Inc", exact=True).first

    @property
    def sector_info(self) -> Locator:
        return self.page.get_by_text("Sector: Consumer Cyclical", exact=True)

    @property
    def base_currency_info(self) -> Locator:
        return self.page.get_by_text("Base: USD", exact=True)

    @property
    def price_block(self) -> Locator:
        # Блок котировки без ARIA-роли — CSS по классу
        return self.page.locator("div.regular-price")

    @property
    def chart_container(self) -> Locator:
        # У графика нет доступной роли. Ссылка полного графика отличает область цены от графиков Financials.
        chart_area = self.page.locator("div.content").filter(has=self.full_chart_link)
        return chart_area.locator(":scope > div.chart")

    @property
    def chart_svg(self) -> Locator:
        return self.chart_container.locator("svg.s-svg")

    def period_button(self, name: str) -> Locator:
        return self.page.get_by_role("button", name=name, exact=True)

    @property
    def full_chart_link(self) -> Locator:
        return self.page.get_by_role("link", name="Open full chart")

    @property
    def description_heading(self) -> Locator:
        return self.page.get_by_role("heading", name="Tesla Inc", level=2)

    @property
    def description_text(self) -> Locator:
        return self.page.get_by_text(re.compile("Tesla, Inc. is an American multinational"))

    @property
    def company_site_link(self) -> Locator:
        return self.page.get_by_role("link", name="www.tesla.com")

    @property
    def financials_heading(self) -> Locator:
        return self.page.get_by_role("heading", name="Financials", level=2)

    @property
    def quarterly_button(self) -> Locator:
        return self.page.get_by_role("button", name="Quarterly", exact=True)

    @property
    def annual_button(self) -> Locator:
        return self.page.get_by_role("button", name="Annual", exact=True)

    @property
    def total_revenue_button(self) -> Locator:
        # Имя содержит изменчивое значение — локатор по префиксу; .first из-за дубликата в SVG графика
        return self.page.get_by_role("button", name=re.compile("Total revenue")).first

    @property
    def net_income_button(self) -> Locator:
        # Имя содержит изменчивое значение — локатор по префиксу; .first из-за дубликата в SVG графика
        return self.page.get_by_role("button", name=re.compile("Net income")).first

    @property
    def related_heading(self) -> Locator:
        return self.page.get_by_role("heading", name="Related tickers", level=2)

    @property
    def related_table(self) -> Locator:
        return self.page.get_by_role("table")

    @property
    def related_number_column(self) -> Locator:
        return self.related_table.get_by_role("columnheader", name="#", exact=True)

    @property
    def related_ticker_links(self) -> Locator:
        return self.related_table.get_by_role("link")

    @property
    def faq_heading(self) -> Locator:
        return self.page.get_by_role("heading", name=re.compile("Frequently asked questions"), level=2)

    @property
    def faq_section(self) -> Locator:
        # Секция FAQ — контейнер по заголовку (по образцу news_section)
        return self.page.get_by_role("main").locator("section").filter(has=self.faq_heading)

    @property
    def faq_items(self) -> Locator:
        # Нативные details/summary без ARIA-ролей — CSS по семантическому тегу внутри секции FAQ
        return self.faq_section.locator("details")

    @property
    def second_faq_item(self) -> Locator:
        # Первый вопрос раскрыт по умолчанию; для сценария раскрытия берём второй (свёрнут)
        return self.faq_items.nth(1)

    @property
    def second_faq_answer(self) -> Locator:
        # Ответ — div[itemprop=acceptedAnswer] (schema.org) внутри details, ARIA-роли нет
        return self.second_faq_item.locator("[itemprop='acceptedAnswer']")

    @property
    def news_section(self) -> Locator:
        # Секция News в основном контенте: h2 «News» дублируется в футере (contentinfo)
        return self.page.get_by_role("main").locator("section").filter(
            has=self.page.get_by_role("heading", name="News", exact=True).first)

    @property
    def news_heading(self) -> Locator:
        return self.news_section.get_by_role("heading", name="News", exact=True)

    @property
    def news_card_titles(self) -> Locator:
        return self.news_section.get_by_role("heading", level=3)

    @property
    def news_cards(self) -> Locator:
        return self.news_section.get_by_role("article")

    @property
    def first_news_card_source_link(self) -> Locator:
        # Ссылка-источник — в footer первой карточки; имя источника не фиксируем (изменчиво)
        return self.news_cards.first.locator("footer").get_by_role("link").first

    @property
    def page_not_found_heading(self) -> Locator:
        return self.page.get_by_role("heading", name=re.compile("404"))

    # Actions

    @allure.step("Проверяем страницу Overview TSLA")
    def should_be_opened(self) -> None:
        with allure.step("URL содержит /nasdaq/tsla"):
            self._expect_url(self._URL_PATTERN, description="/nasdaq/tsla")
        with allure.step("Заголовок страницы содержит NASDAQ:TSLA"):
            self._expect_page_title(re.compile(r"NASDAQ:TSLA"), description="NASDAQ:TSLA")
        with allure.step("Заголовок h1 с тикером TSLA виден"):
            self._expect_visible(self.symbol_heading, description="заголовок h1 с тикером TSLA")
            self._expect_contains_text(self.symbol_heading, "TSLA", description="заголовок h1")

    @allure.step("Проверяем шапку символа")
    def assert_symbol_header(self) -> None:
        # Пометка «Delayed (15 minutes)» из checklist зависит от торговой сессии и вне её не
        # рендерится (probe run 20261127: строки нет в HTML) — в проверку не включена
        with allure.step("Имя компании «Tesla Inc» видно"):
            self._expect_visible(self.company_name, description="имя компании «Tesla Inc» в шапке")
        with allure.step("Строка «Sector: Consumer Cyclical» видна"):
            self._expect_visible(self.sector_info, description="строка «Sector: Consumer Cyclical»")
        with allure.step("Строка «Base: USD» видна"):
            self._expect_visible(self.base_currency_info, description="строка «Base: USD»")

    @allure.step("Проверяем формат блока цены")
    def assert_price_block_format(self) -> None:
        # Подпись «Market Price» из checklist не проверяется: элемент сессионно-зависим
        # (probe run 20261127: в DOM есть, но display:none) — видимость нестабильна
        with allure.step("Блок цены виден"):
            self._expect_visible(self.price_block, description="блок цены")
        with allure.step("Блок цены содержит число и валюту USD"):
            self._expect_contains_text(self.price_block, re.compile(r"\d"), description="цифры цены")
            self._expect_contains_text(self.price_block, "USD", description="валюта USD")
        with allure.step("Изменение цены указано в процентах со знаком"):
            self._expect_contains_text(
                self.price_block, re.compile(r"[+-]\d+(\.\d+)?%"), description="изменение цены в %")

    @allure.step("Проверяем, что блок цены не пустой")
    def assert_price_block_not_empty(self) -> None:
        with allure.step("Блок цены виден и содержит цифры"):
            self._expect_visible(self.price_block, description="блок цены")
            self._expect_contains_text(self.price_block, re.compile(r"\d"), description="цифры цены")

    @allure.step("Проверяем видимость графика цены и кнопок периода")
    def assert_chart_periods_visible(self) -> None:
        with allure.step("Ждём до 15 секунд, пока график цены (SVG) станет видимым"):
            self._expect_visible(self.chart_svg, description="SVG графика цены", timeout=15000)
        with allure.step("Проверяем видимость кнопок выбора периода"):
            for name in CHART_PERIODS:
                with allure.step(f"Кнопка периода «{name}» видна"):
                    self._expect_visible(self.period_button(name), description=f"кнопка периода «{name}»")

    @allure.step("Переключаем период графика на '{name}'")
    def select_chart_period(self, name: str) -> None:
        self.chart_container.scroll_into_view_if_needed()
        self._expect_visible(self.chart_svg, description="SVG графика цены", timeout=15000)
        self.period_button(name).click()

    @allure.step("Открываем полноэкранный график")
    def open_full_chart(self) -> None:
        self.full_chart_link.click()

    @allure.step("Проверяем URL полноэкранного графика")
    def assert_full_chart_url(self) -> None:
        self._expect_url(self._FULL_CHART_URL_PATTERN, description="/en/chart/nasdaq/tsla")

    @allure.step("Проверяем секцию описания компании")
    def assert_company_description(self) -> None:
        self.description_heading.scroll_into_view_if_needed()
        with allure.step("Заголовок h2 «Tesla Inc» виден"):
            self._expect_visible(self.description_heading, description="заголовок h2 «Tesla Inc»")
        with allure.step("Текст описания компании виден"):
            self._expect_visible(self.description_text, description="начало текста описания компании")
        with allure.step("Ссылка «www.tesla.com» видна"):
            self._expect_visible(self.company_site_link, description="ссылка «www.tesla.com»")

    @allure.step("Проверяем секцию Financials")
    def assert_financials_section(self) -> None:
        # Переключатели %/Value из checklist не проверяются: монтируются не при каждой загрузке
        # (probe run 20261127: в 11:50 UTC есть, в 12:25 UTC нет в DOM) — наличие нестабильно
        self.financials_heading.scroll_into_view_if_needed()
        with allure.step("Заголовок «Financials» виден"):
            self._expect_visible(self.financials_heading, description="заголовок «Financials»")
        with allure.step("Переключатели периода Quarterly и Annual видны"):
            self._expect_visible(self.quarterly_button, description="кнопка «Quarterly»")
            self._expect_visible(self.annual_button, description="кнопка «Annual»")
        with allure.step("Кнопки метрик Total revenue и Net income видны"):
            self._expect_visible(self.total_revenue_button, description="кнопка метрики «Total revenue»")
            self._expect_visible(self.net_income_button, description="кнопка метрики «Net income»")

    @allure.step("Проверяем секцию Related tickers")
    def assert_related_tickers(self) -> None:
        self.related_heading.scroll_into_view_if_needed()
        with allure.step("Заголовок «Related tickers» виден"):
            self._expect_visible(self.related_heading, description="заголовок «Related tickers»")
        with allure.step("Таблица related-тикеров видна"):
            self._expect_visible(self.related_table, description="таблица related-тикеров")
        with allure.step("Колонка '#' присутствует"):
            self._expect_visible(self.related_number_column, description="колонка «#» таблицы related-тикеров")
        for column in RELATED_COLUMNS:
            with allure.step(f"Колонка '{column}' присутствует"):
                self._expect_contains_text(self.related_table, column, description=f"колонка «{column}»")
        with allure.step("Есть хотя бы одна ссылка на тикер"):
            self._expect_visible(self.related_ticker_links.first, description="ссылка на related-тикер")

    @allure.step("Проверяем секцию FAQ")
    def assert_faq_section(self) -> None:
        self.faq_heading.scroll_into_view_if_needed()
        with allure.step("Заголовок FAQ виден"):
            self._expect_visible(self.faq_heading, description="заголовок FAQ")
        with allure.step("Список вопросов не пуст и виден"):
            self._expect_visible(self.faq_items.first, description="вопрос FAQ (summary)")

    @allure.step("Переключаем второй вопрос FAQ")
    def toggle_second_faq(self) -> None:
        self.second_faq_item.locator("summary").click()

    @allure.step("Проверяем секцию News")
    def assert_news_section(self) -> None:
        self.news_heading.scroll_into_view_if_needed()
        with allure.step("Заголовок секции News виден"):
            self._expect_visible(self.news_heading, description="заголовок секции «News»")
        with allure.step("Карточка новости с заголовком видна"):
            self._expect_visible(self.news_card_titles.first, description="заголовок карточки новости")
        with allure.step("Ссылка-источник в первой карточке новости видна"):
            self._expect_visible(
                self.first_news_card_source_link, description="ссылка-источник первой карточки новости")

    @allure.step("Открываем страницу Dividends напрямую")
    def open_dividends_page(self) -> None:
        self.page.goto(self._DIVIDENDS_URL)

    @allure.step("Проверяем страницу 404")
    def assert_page_not_found(self) -> None:
        with allure.step("Заголовок страницы 404 виден"):
            self._expect_visible(self.page_not_found_heading, description="заголовок «404»")
        with allure.step("Title страницы содержит 404"):
            self._expect_page_title(re.compile(r"404"), description="404")
