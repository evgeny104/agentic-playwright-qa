"""
Техника: Equivalence Partitioning + State Transition + Positive/Negative + Decision Table

EP — представители классов элементов (шапка, секции, вкладки, колонки таблицы);
State Transition — периоды графика (aria-pressed), раскрытие FAQ, переходы по вкладкам;
Positive/Negative — формат цены, отсутствие вкладки Dividends и 404 по прямому URL;
Decision Table — целевой URL зависит от выбранной вкладки.
"""
import re

import allure
from playwright.sync_api import expect

from pages.tsla.overview_page import (
    CHART_PERIODS,
    DEFAULT_CHART_PERIOD,
    NON_DEFAULT_PERIODS,
    TslaOverviewPage,
)


@allure.feature("Вкладка Overview TSLA")
class TestOverviewPage:

    @allure.title("Открытие вкладки Overview: URL, title и заголовок h1")
    @allure.label("checklist_id", "TSLA-OVW-001")
    @allure.description("Сверяем URL обзора и title вкладки браузера. Заголовок страницы виден и содержит «TSLA».")
    def test_overview_opens(self, tsla_overview: TslaOverviewPage):
        tsla_overview.should_be_opened()

    @allure.title("Шапка символа: имя компании, сектор и валюта")
    @allure.label("checklist_id", "TSLA-OVW-002")
    @allure.description("В шапке видны «Tesla Inc», «Sector: Consumer Cyclical» и «Base: USD».")
    def test_symbol_header(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_symbol_header()

    @allure.title("Блок цены: значение в USD и изменение в процентах со знаком")
    @allure.label("checklist_id", "TSLA-OVW-003")
    @allure.description("Блок цены виден, содержит цифры и валюту USD. Изменение цены указано в процентах со знаком.")
    def test_price_block_format(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_price_block_format()

    @allure.title("График цены TSLA виден, кнопки всех периодов доступны")
    @allure.description(
        "Открываем вкладку Overview TSLA и ждём до 15 секунд появления графика цены. "
        f"Затем проверяем, что кнопки {', '.join(CHART_PERIODS)} видны и доступны для нажатия. "
        "Проверка выполняется без переключения периода."
    )
    @allure.label("checklist_id", "TSLA-OVW-004")
    def test_chart_periods_visible(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_chart_periods_visible()
        with allure.step("Проверяем, что кнопки периодов доступны для нажатия"):
            for name in CHART_PERIODS:
                with allure.step(f"Кнопка периода «{name}» доступна для нажатия"):
                    expect(tsla_overview.period_button(name)).to_be_enabled()

    @allure.title("График цены: период 1Y активен по умолчанию")
    @allure.label("checklist_id", "TSLA-OVW-005")
    @allure.description("После открытия Overview кнопка 1Y выбрана, остальные кнопки периода не выбраны.")
    def test_default_chart_period(self, tsla_overview: TslaOverviewPage):
        with allure.step(f"Проверяем, что выбран период {DEFAULT_CHART_PERIOD}"):
            expect(tsla_overview.period_button(DEFAULT_CHART_PERIOD)).to_have_attribute("aria-pressed", "true")
        for name in NON_DEFAULT_PERIODS:
            with allure.step(f"Проверяем, что период {name} не выбран"):
                expect(tsla_overview.period_button(name)).to_have_attribute("aria-pressed", "false")

    @allure.title("График цены: переключение периода с 1Y на 1D")
    @allure.label("checklist_id", "TSLA-OVW-006")
    @allure.description("Выбираем 1D. График остаётся видимым, кнопка 1D становится активной, выделение 1Y снимается.")
    def test_switch_chart_period(self, tsla_overview: TslaOverviewPage):
        tsla_overview.select_chart_period("1D")
        with allure.step("Проверяем, что активен новый период 1D"):
            expect(tsla_overview.period_button("1D")).to_have_attribute("aria-pressed", "true")
        with allure.step(f"Проверяем, что период {DEFAULT_CHART_PERIOD} больше не выбран"):
            expect(tsla_overview.period_button(DEFAULT_CHART_PERIOD)).to_have_attribute("aria-pressed", "false")

    @allure.title("Навигация: четыре вкладки видимы, Overview — текущая")
    @allure.label("checklist_id", "TSLA-OVW-007")
    @allure.description("Проверяем, что видны четыре вкладки TSLA и текущей отмечена Overview.")
    def test_tabs_visible(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_all_tabs_visible()
        with allure.step("Проверяем, что Overview отмечена как текущая вкладка"):
            expect(tsla_overview.tab_link("Overview")).to_have_attribute("aria-current", "true")

    @allure.title("Навигация: переходы на Statement, Statistics и Documents")
    @allure.label("checklist_id", "TSLA-OVW-008")
    @allure.description(
        "Из Overview открываем Statement, Statistics и Documents. Сверяем их URL и возвращаемся на Overview."
    )
    def test_tabs_navigation(self, tsla_overview: TslaOverviewPage):
        tsla_overview.go_to_tab("Statement")
        with allure.step("Проверяем URL вкладки Statement: /nasdaq/tsla/statement"):
            expect(tsla_overview.page).to_have_url(re.compile(r"/nasdaq/tsla/statement"))
        tsla_overview.go_to_tab("Overview")
        tsla_overview.go_to_tab("Statistics")
        with allure.step("Проверяем URL вкладки Statistics: /nasdaq/tsla/statistics"):
            expect(tsla_overview.page).to_have_url(re.compile(r"/nasdaq/tsla/statistics"))
        tsla_overview.go_to_tab("Overview")
        tsla_overview.go_to_tab("Documents")
        with allure.step("Проверяем URL вкладки Documents: /nasdaq/tsla/documents"):
            expect(tsla_overview.page).to_have_url(re.compile(r"/nasdaq/tsla/documents"))
        tsla_overview.go_to_tab("Overview")
        with allure.step("Проверяем, что Overview снова отмечена как текущая вкладка"):
            expect(tsla_overview.tab_link("Overview")).to_have_attribute("aria-current", "true")

    @allure.title("Ссылка Open full chart ведёт на полноэкранный график")
    @allure.label("checklist_id", "TSLA-OVW-009")
    @allure.description("Нажимаем «Open full chart». Итоговый URL ведёт на полноэкранный график TSLA.")
    def test_open_full_chart(self, tsla_overview: TslaOverviewPage):
        tsla_overview.open_full_chart()
        tsla_overview.assert_full_chart_url()

    @allure.title("Секция описания: заголовок, текст о компании и внешняя ссылка")
    @allure.label("checklist_id", "TSLA-OVW-010")
    @allure.description("В описании компании видны заголовок «Tesla Inc», текст и ссылка «www.tesla.com».")
    def test_company_description(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_company_description()

    @allure.title("Секция Financials: переключатели периода и метрики")
    @allure.label("checklist_id", "TSLA-OVW-011")
    @allure.description("В разделе Financials видны кнопки Quarterly, Annual, Total revenue и Net income.")
    def test_financials_section(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_financials_section()

    @allure.title("Секция Related tickers: таблица котировок и ссылки на тикеры")
    @allure.label("checklist_id", "TSLA-OVW-012")
    @allure.description(
        "В разделе Related tickers видны таблица, ожидаемые колонки котировок и хотя бы одна ссылка на тикер."
    )
    def test_related_tickers(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_related_tickers()

    @allure.title("Секция FAQ: список вопросов и раскрытие ответа")
    @allure.label("checklist_id", "TSLA-OVW-013")
    @allure.description("Открываем второй вопрос FAQ. После первого нажатия ответ виден, после повторного скрывается.")
    def test_faq_toggle(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_faq_section()
        tsla_overview.toggle_second_faq()
        with allure.step("Проверяем, что ответ на второй вопрос стал виден"):
            expect(tsla_overview.second_faq_answer).to_be_visible()
        tsla_overview.toggle_second_faq()
        with allure.step("Проверяем, что ответ на второй вопрос скрылся"):
            expect(tsla_overview.second_faq_answer).to_be_hidden()

    @allure.title("Секция News: заголовок и карточки новостей со ссылками")
    @allure.label("checklist_id", "TSLA-OVW-014")
    @allure.description("В разделе News видны заголовок, заголовок первой карточки и ссылка на новость.")
    def test_news_section(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_news_section()

    @allure.title("Вкладки Dividends нет, прямой URL открывает страницу «404»")
    @allure.label("checklist_id", "TSLA-OVW-015")
    @allure.description("Проверяем отсутствие вкладки Dividends. По прямому URL отображается страница «404».")
    def test_no_dividends_tab(self, tsla_overview: TslaOverviewPage):
        with allure.step("Проверяем, что вкладки Dividends нет в навигации"):
            expect(tsla_overview.tab_link("Dividends")).to_have_count(0)
        tsla_overview.open_dividends_page()
        tsla_overview.assert_page_not_found()

    @allure.title("Блок цены не пустой: нет пустого значения или 'N/A'")
    @allure.label("checklist_id", "TSLA-OVW-016")
    @allure.description("Блок цены виден и содержит цифры. В блоке отсутствует текст «N/A».")
    def test_price_block_not_empty(self, tsla_overview: TslaOverviewPage):
        tsla_overview.assert_price_block_not_empty()
        with allure.step("Проверяем отсутствие текста «N/A» в блоке цены"):
            expect(tsla_overview.price_block).not_to_contain_text("N/A")
