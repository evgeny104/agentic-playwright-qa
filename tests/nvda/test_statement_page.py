import allure

from pages.nvda.statement_page import NvdaStatementPage


@allure.title("Открытие вкладки Statement NVDA")
@allure.description("Открываем Statement NVDA. Проверяем адрес вкладки и видимость строки с заголовками таблицы.")
def test_statement_page_opens(nvda_statement: NvdaStatementPage):
    nvda_statement.should_be_opened()


@allure.title("Годы и колонка TTM в таблице Statement NVDA")
@allure.description("Сверяем подписи годовых колонок с ожидаемыми годами. Последняя колонка должна называться «TTM».")
def test_year_columns_present(nvda_statement: NvdaStatementPage):
    expected_years = ("2020", "2021", "2022", "2023", "2024", "2025")
    nvda_statement.check_years(expected_years)
