import re

import allure
from playwright.sync_api import Error, Locator, Page, expect


class BasePage:

    def __init__(self, page: Page):
        self.page = page

    def _expect_visible(self, locator: Locator, description: str, timeout: int = 5000) -> None:
        """Проверяет видимость элемента; при падении — чистое Expected/Actual без Aria-snapshot."""
        try:
            expect(locator).to_be_visible(timeout=timeout)
        except AssertionError:
            allure.attach(
                f"Ожидалось:  «{description}» — виден на странице\n"
                f"Фактически: элемент не найден",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(f"Не найдено на странице: «{description}»") from None

    def _expect_text(self, locator: Locator, expected: str, description: str) -> None:
        """Проверяет точный текст; при падении показывает ожидаемое vs фактическое."""
        try:
            expect(locator).to_have_text(expected)
        except AssertionError:
            try:
                actual = locator.inner_text().strip()
            except Error:
                actual = "не удалось получить значение"
            allure.attach(
                f"Ожидалось:  «{description}» = «{expected}»\n"
                f"Фактически: «{actual}»",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(
                f"«{description}»: ожидалось «{expected}», получено «{actual}»"
            ) from None

    def _expect_contains_text(self, locator: Locator, expected: str, description: str) -> None:
        """Проверяет наличие подстроки; при падении показывает ожидаемое vs фактическое."""
        try:
            expect(locator).to_contain_text(expected)
        except AssertionError:
            try:
                actual = locator.inner_text().strip()
            except Error:
                actual = "не удалось получить значение"
            allure.attach(
                f"Ожидалось:  «{description}» содержит «{expected}»\n"
                f"Фактически: «{actual}»",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(
                f"«{description}» не содержит «{expected}»; получено: «{actual}»"
            ) from None

    def _expect_url(self, pattern, description: str) -> None:
        """Проверяет URL страницы; при падении показывает ожидаемый паттерн vs фактический URL."""
        if isinstance(pattern, str):
            pattern = re.compile(pattern)
        try:
            expect(self.page).to_have_url(pattern)
        except AssertionError:
            try:
                actual = self.page.url
            except Error:
                actual = "не удалось получить URL"
            allure.attach(
                f"Ожидалось:  URL содержит «{description}»\n"
                f"Фактически: «{actual}»",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(
                f"URL страницы не содержит «{description}»; получено: «{actual}»"
            ) from None

    def _expect_page_title(self, pattern, description: str) -> None:
        """Проверяет заголовок страницы; при падении показывает фактический title."""
        try:
            expect(self.page).to_have_title(pattern)
        except AssertionError:
            try:
                actual = self.page.title()
            except Error:
                actual = "не удалось получить title"
            allure.attach(
                f"Ожидалось:  заголовок страницы содержит «{description}»\n"
                f"Фактически: «{actual}»",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(
                f"Заголовок страницы не содержит «{description}»; получено: «{actual}»"
            ) from None

    def _expect_attribute(
        self, locator: Locator, name: str, value: str, description: str,
        timeout: int = 5000,
    ) -> None:
        """Проверяет атрибут элемента; при падении показывает ожидаемое vs фактическое."""
        try:
            expect(locator).to_have_attribute(name, value, timeout=timeout)
        except AssertionError:
            try:
                actual = locator.get_attribute(name)
            except Error:
                actual = "не удалось получить атрибут"
            allure.attach(
                f"Ожидалось:  «{description}» — атрибут «{name}» = «{value}»\n"
                f"Фактически: «{actual}»",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(
                f"«{description}»: атрибут «{name}» ожидалось «{value}», получено «{actual}»"
            ) from None

    def _expect_enabled(self, locator: Locator, description: str) -> None:
        """Проверяет, что элемент доступен для нажатия."""
        try:
            expect(locator).to_be_enabled()
        except AssertionError:
            allure.attach(
                f"Ожидалось:  «{description}» — доступен для нажатия\n"
                f"Фактически: элемент недоступен",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(f"Элемент «{description}» недоступен для нажатия") from None

    def _expect_numeric_value(
        self, raw: str, description: str
    ) -> float:
        """Парсит строку как число; при неудаче бросает AssertionError."""
        try:
            return float(raw.replace(",", ""))
        except ValueError:
            allure.attach(
                f"Ожидалось:  «{description}» — число\n"
                f"Фактически: «{raw}»",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(
                f"«{description}» не является числом: «{raw}»"
            ) from None

    def _expect_numeric_gt(
        self, raw: str, min_value: float, description: str
    ) -> None:
        """Проверяет, что числовое значение строго больше min_value."""
        value = self._expect_numeric_value(raw, description)
        if value <= min_value:
            allure.attach(
                f"Ожидалось:  «{description}» > {min_value}\n"
                f"Фактически: {value}",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(
                f"«{description}» должно быть > {min_value}, получено {value}"
            ) from None

    def _expect_numeric_in_range(
        self, raw: str, min_value: float, max_value: float, description: str
    ) -> None:
        """Проверяет, что числовое значение строго в диапазоне (min_value, max_value)."""
        value = self._expect_numeric_value(raw, description)
        if not (min_value < value < max_value):
            allure.attach(
                f"Ожидалось:  «{description}» между {min_value} и {max_value}\n"
                f"Фактически: {value}",
                name="Expected vs Actual",
                attachment_type=allure.attachment_type.TEXT,
            )
            raise AssertionError(
                f"«{description}» должно быть между {min_value} и "
                f"{max_value}, получено {value}"
            ) from None

    def _expect_numeric_missing(
        self, raw: str, description: str
    ) -> None:
        """Проверяет, что значение не является числом (например, '—')."""
        try:
            float(raw.replace(",", ""))
        except ValueError:
            return
        allure.attach(
            f"Ожидалось:  «{description}» отсутствует (не число)\n"
            f"Фактически: «{raw}»",
            name="Expected vs Actual",
            attachment_type=allure.attachment_type.TEXT,
        )
        raise AssertionError(
            f"«{description}» ожидалось отсутствующим, получено «{raw}»"
        ) from None
