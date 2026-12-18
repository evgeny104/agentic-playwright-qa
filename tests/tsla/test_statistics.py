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

    @allure.title("Открытие TSLA Statistics: URL, title и навигация")
    @allure.label("checklist_id", "TSLA-STATISTICS-001")
    @allure.description("Сверяем прямой URL и title Statistics TSLA. Заголовок тикера и вкладка Statistics видны.")
    def test_statistics_opens(self, tsla_statistics: TslaStatisticsPage):
        tsla_statistics.should_be_opened()

    @allure.title("На странице Statistics виден заголовок «TSLA»")
    @allure.label("checklist_id", "TSLA-STATISTICS-002")
    @allure.description("На вкладке Statistics виден заголовок с точным текстом «TSLA».")
    def test_symbol_heading_visible(self, tsla_statistics: TslaStatisticsPage):
        tsla_statistics.assert_symbol_heading_visible()

    @allure.title("Видны Financials и семь подписей разделов статистики")
    @allure.label("checklist_id", "TSLA-STATISTICS-003")
    @allure.description("Проверяем видимость заголовка TSLA, Financials и семи подписей разделов финансовой статистики.")
    def test_statistics_sections_visible(self, tsla_statistics: TslaStatisticsPage):
        tsla_statistics.assert_statistics_sections_visible()
