import allure
import pytest

from pages.nvda.statistics_page import NvdaStatisticsPage

VALUATION_METRICS = [
    "Price to earnings ratio",
    "Price to sales ratio",
    "Price to book ratio",
]
PROFITABILITY_METRICS = [
    "Gross margin %",
    "Operating margin %",
    "Net margin %",
]
LIQUIDITY_METRICS = ["Quick ratio", "Current ratio"]


@allure.feature("Вкладка Statistics NVDA")
class TestStatisticsPage:

    @allure.title("Открытие NVDA Statistics: URL без редиректа и видимость таблицы")
    @allure.label("checklist_id", "NVDA-STATISTICS-001")
    @allure.description("Открываем Statistics NVDA. Сверяем URL и проверяем видимость таблицы.")
    def test_statistics_page_opens(self, nvda_statistics: NvdaStatisticsPage):
        nvda_statistics.should_be_opened()

    @allure.title("Title страницы NVDA Statistics содержит NVIDIA Corporation")
    @allure.label("checklist_id", "NVDA-STATISTICS-002")
    @allure.description("Проверяем title страницы NVDA Statistics.")
    def test_statistics_title(self, nvda_statistics: NvdaStatisticsPage):
        nvda_statistics.assert_page_title()

    @allure.title("Главный заголовок NVDA и подзаголовок Financials видны")
    @allure.label("checklist_id", "NVDA-STATISTICS-003")
    @allure.description("Проверяем видимость заголовков h1 «NVDA» и h2 «Financials».")
    def test_symbol_and_financials_heading_visible(
        self, nvda_statistics: NvdaStatisticsPage
    ):
        nvda_statistics.assert_symbol_and_financials_heading_visible()

    @allure.title("Вкладки навигации символа: все пять вкладок видны, STATISTICS активна")
    @allure.label("checklist_id", "NVDA-STATISTICS-004")
    @allure.description(
        "Проверяем видимость пяти вкладок навигации и активное состояние STATISTICS."
    )
    def test_symbol_navigation_tabs_visible(
        self, nvda_statistics: NvdaStatisticsPage
    ):
        nvda_statistics.assert_navigation_tabs_visible()

    @allure.title("Разделы статистики: Financials и шесть групп метрик видны")
    @allure.label("checklist_id", "NVDA-STATISTICS-005")
    @allure.description("Проверяем видимость Financials и шести групп метрик.")
    def test_statistics_sections_visible(self, nvda_statistics: NvdaStatisticsPage):
        nvda_statistics.assert_statistics_sections_visible()

    @allure.title("Переключатель периодичности: по умолчанию активен ANNUAL")
    @allure.label("checklist_id", "NVDA-STATISTICS-006")
    @allure.description("Проверяем начальное состояние переключателя ANNUAL/QUARTERLY.")
    def test_period_switch_default_annual(
        self, nvda_statistics: NvdaStatisticsPage
    ):
        nvda_statistics.assert_period_switch_default_annual()

    @allure.title("Переключение периодичности с ANNUAL на QUARTERLY")
    @allure.label("checklist_id", "NVDA-STATISTICS-007")
    @allure.description("Нажимаем QUARTERLY и проверяем смену активной кнопки.")
    def test_period_switch_to_quarterly(
        self, nvda_statistics: NvdaStatisticsPage
    ):
        nvda_statistics.assert_period_switch_to_quarterly()

    @allure.title("Заголовок таблицы содержит граничные колонки Value и Current")
    @allure.label("checklist_id", "NVDA-STATISTICS-008")
    @allure.description("Проверяем заголовочную строку таблицы.")
    def test_table_header_has_boundary_columns(
        self, nvda_statistics: NvdaStatisticsPage
    ):
        nvda_statistics.assert_header_has_years()

    @pytest.mark.parametrize("metric", VALUATION_METRICS)
    @allure.title("Оценочный мультипликатор присутствует: {metric}")
    @allure.label("checklist_id", "NVDA-STATISTICS-009")
    @allure.description("Проверяем видимость оценочных мультипликаторов.")
    def test_valuation_metric_present(
        self, nvda_statistics: NvdaStatisticsPage, metric: str
    ):
        allure.dynamic.parameter("Метрика", metric)
        nvda_statistics.assert_metrics_present(metric)

    @pytest.mark.parametrize("metric", PROFITABILITY_METRICS)
    @allure.title("Показатель рентабельности присутствует: {metric}")
    @allure.label("checklist_id", "NVDA-STATISTICS-010")
    @allure.description("Проверяем видимость показателей рентабельности.")
    def test_profitability_metric_present(
        self, nvda_statistics: NvdaStatisticsPage, metric: str
    ):
        allure.dynamic.parameter("Метрика", metric)
        nvda_statistics.assert_metrics_present(metric)

    @pytest.mark.parametrize("metric", LIQUIDITY_METRICS)
    @allure.title("Коэффициент ликвидности присутствует: {metric}")
    @allure.label("checklist_id", "NVDA-STATISTICS-011")
    @allure.description("Проверяем видимость коэффициентов ликвидности.")
    def test_liquidity_metric_present(
        self, nvda_statistics: NvdaStatisticsPage, metric: str
    ):
        allure.dynamic.parameter("Метрика", metric)
        nvda_statistics.assert_metrics_present(metric)

    @allure.title("Current P/E — валидное положительное число")
    @allure.label("checklist_id", "NVDA-STATISTICS-012")
    @allure.description("Проверяем в POM, что Current P/E — число больше нуля.")
    def test_pe_ratio_current_value_is_numeric(
        self, nvda_statistics: NvdaStatisticsPage
    ):
        nvda_statistics.assert_metric_current_positive_number(
            "Price to earnings ratio"
        )

    @allure.title("Gross margin % Current строго между 0 и 100")
    @allure.label("checklist_id", "NVDA-STATISTICS-013")
    @allure.description("Проверяем в POM, что Gross margin % Current в диапазоне (0, 100).")
    def test_gross_margin_below_100(self, nvda_statistics: NvdaStatisticsPage):
        nvda_statistics.assert_metric_current_in_range("Gross margin %", 0, 100)

    @allure.title("Price to sales ratio: отсутствие числового Current ('—')")
    @allure.label("checklist_id", "NVDA-STATISTICS-014")
    @allure.description("Проверяем в POM, что Current Price to sales ratio отсутствует.")
    def test_price_to_sales_current_missing(
        self, nvda_statistics: NvdaStatisticsPage
    ):
        nvda_statistics.assert_metric_current_is_missing("Price to sales ratio")
