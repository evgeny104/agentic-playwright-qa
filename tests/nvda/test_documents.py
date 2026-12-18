"""
Техника: Boundary Value Analysis + Equivalence Partitioning

BVA — первый документ (нижняя граница списка) и общее количество > 0.
      href: пустая строка или "#" = невалидная граница; непустой путь = валидная.

EP — ссылки делятся на классы: валидные (непустой href, не якорь "#"),
     невалидные (пустые, только "#"). Все документы должны быть из валидного класса.
"""
import allure
from playwright.sync_api import expect
from pages.nvda.documents_page import NvdaDocumentsPage


@allure.feature("Вкладка Documents NVDA")
class TestDocumentsPage:

    @allure.title("Страница Documents открывается с корректным URL")
    @allure.description("Открываем Documents NVDA. Сверяем URL и проверяем видимость раздела документов.")
    def test_documents_page_opens(self, nvda_documents: NvdaDocumentsPage):
        # Smoke: страница достижима и URL корректен
        nvda_documents.should_be_opened()

    @allure.title("Раздел документов виден на странице")
    @allure.description("На вкладке Documents NVDA виден раздел со списком документов.")
    def test_documents_section_visible(self, nvda_documents: NvdaDocumentsPage):
        # Smoke: основной контейнер рендерится
        with allure.step("Проверяем видимость раздела документов"):
            expect(nvda_documents.documents_section).to_be_visible()

    @allure.title("Список документов не пустой")
    @allure.description("На вкладке Documents NVDA виден хотя бы один документ.")
    def test_documents_list_not_empty(self, nvda_documents: NvdaDocumentsPage):
        # BVA: нижняя граница — минимум 1 документ в списке
        nvda_documents.assert_documents_not_empty()

    @allure.title("Количество документов больше нуля")
    @allure.description("Подсчитываем документы в списке. Ожидаем хотя бы одну запись.")
    def test_documents_count_positive(self, nvda_documents: NvdaDocumentsPage):
        # BVA: граничное значение количества — > 0
        count = nvda_documents.get_documents_count()
        with allure.step(f"Проверяем, что в списке есть документы. Найдено: {count}"):
            assert count > 0, f"Ожидается минимум 1 документ, найдено: {count}"

    @allure.title("У первого документа указан адрес ссылки")
    @allure.description("Проверяем, что у первого документа указан адрес ссылки, отличный от «#».")
    def test_first_document_has_valid_href(self, nvda_documents: NvdaDocumentsPage):
        # BVA: первый элемент (нижняя граница) имеет непустой href
        # EP: href принадлежит классу «валидных ссылок» (не пустой и не "#")
        with allure.step("Проверяем, что ссылка первого документа имеет непустой адрес, отличный от «#»"):
            href = nvda_documents.first_document_link.get_attribute("href")
            assert href and href != "#", f"Первый документ должен иметь непустой href, получено: '{href}'"

    @allure.title("У всех документов указаны адреса ссылок")
    @allure.description("Проверяем адрес каждой ссылки в списке. Адрес должен быть непустым и отличаться от «#».")
    def test_all_document_links_have_href(self, nvda_documents: NvdaDocumentsPage):
        # EP: любая ссылка из списка — представитель класса «валидные ссылки»
        count = nvda_documents.get_documents_count()
        for i in range(count):
            link = nvda_documents.document_links.nth(i)
            with allure.step(f"Проверяем адрес ссылки документа №{i + 1}"):
                href = link.get_attribute("href")
                assert href and href != "#", f"Документ #{i + 1}: недопустимый href='{href}'"
