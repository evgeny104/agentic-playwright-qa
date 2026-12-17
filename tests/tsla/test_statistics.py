"""
Техника: Smoke Testing + Positive/Negative + Equivalence Partitioning

Smoke — открытие прямого URL Statistics без редиректа, проверка title и видимости вкладки;
Positive/Negative — валидный класс заголовка h1 'TSLA' (видимый, точный текст);
Equivalence Partitioning — 7 подписей разделов section.financials как класс эквивалентных заголовков.
"""
import allure

from pages.tsla.statistics_page import TslaStatisticsPage


@allure.feature("Вкладка Statistics TSLA")
class TestStatisticsPage:

    @allure.title("Открытие TSLA Statistics: URL без редиректа и title страницы")
    @allure.label("checklist_id", "TSLA-STATISTICS-001")
    def test_statistics_opens(self, tsla_statistics: TslaStatisticsPage):
        tsla_statistics.should_be_opened()

    @allure.title("Заголовок страницы TSLA Statistics: виден heading 'TSLA'")
    @allure.label("checklist_id", "TSLA-STATISTICS-002")
    def test_symbol_heading_visible(self, tsla_statistics: TslaStatisticsPage):
        tsla_statistics.assert_symbol_heading_visible()

    @allure.title("Разделы статистики: видимы Financials и все 7 подписей section.financials")
    @allure.label("checklist_id", "TSLA-STATISTICS-003")
    def test_statistics_sections_visible(self, tsla_statistics: TslaStatisticsPage):
        tsla_statistics.assert_statistics_sections_visible()
