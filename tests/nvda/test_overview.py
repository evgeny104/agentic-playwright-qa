"""
Техника: Smoke Testing + Checklist

Smoke — базовые проверки: страница открылась, ключевые элементы видны.
Checklist — перечень обязательных блоков страницы Overview.
"""
import allure
from playwright.sync_api import expect
from pages.nvda.symbol_page import NvdaSymbolPage


@allure.feature("Вкладка Overview NVDA")
class TestOverviewPage:

    @allure.title("Страница Overview открывается с корректным URL")
    @allure.description("Открываем Overview NVDA. URL соответствует странице акции, заголовок с тикером виден.")
    def test_overview_opens(self, nvda_overview: NvdaSymbolPage):
        # Smoke: страница достижима и URL корректен
        nvda_overview.should_be_opened()

    @allure.title("Заголовок с тикером NVDA виден на странице")
    @allure.description("На странице Overview NVDA пользователь видит заголовок тикера.")
    def test_nvidia_heading_visible(self, nvda_overview: NvdaSymbolPage):
        # Checklist: заголовок с тикером — обязательный элемент страницы
        with allure.step("Проверяем видимость заголовка NVDA"):
            expect(nvda_overview.symbol_heading).to_be_visible()

    @allure.title("Заголовок содержит тикер 'NVDA'")
    @allure.description("Заголовок на странице Overview содержит текст «NVDA».")
    def test_nvidia_heading_text(self, nvda_overview: NvdaSymbolPage):
        # h1 отображает тикер "NVDA", а не полное название компании
        with allure.step("Проверяем текст заголовка «NVDA»"):
            expect(nvda_overview.symbol_heading).to_contain_text("NVDA")

    @allure.title("Текущая цена акции отображается")
    @allure.description("На странице Overview NVDA видно значение текущей цены акции.")
    def test_price_is_displayed(self, nvda_overview: NvdaSymbolPage):
        # Checklist: котировка — ключевой элемент страницы тикера
        with allure.step("Проверяем видимость текущей цены NVDA"):
            expect(nvda_overview.price_value).to_be_visible()

    @allure.title("График цены присутствует на странице")
    @allure.description("На странице Overview NVDA видна область графика цены.")
    def test_chart_is_present(self, nvda_overview: NvdaSymbolPage):
        # Checklist: графический виджет обязателен для страницы символа
        with allure.step("Проверяем видимость области графика NVDA"):
            expect(nvda_overview.chart_container).to_be_visible()

    @allure.title("Описание компании отображается")
    @allure.description("На странице Overview NVDA виден блок с описанием компании Nvidia.")
    def test_company_description_visible(self, nvda_overview: NvdaSymbolPage):
        # Checklist: блок с информацией о компании
        with allure.step("Проверяем видимость описания компании Nvidia"):
            expect(nvda_overview.company_description).to_be_visible()
