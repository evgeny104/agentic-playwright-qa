---
name: pw-review
description: Чеклист ревью автотестов — конвенции, traceability, запрещённые паттерны, вердикты
whenToUse: При ревью checklist и кода автотестов (агент test-reviewer)
---

# Ревью автотестов

Вход: checklist, файлы кода, pytest_summary, ruff/line-length отчёты, collect_list.
Выход: review-result JSON (verdict + findings). Ничего не правишь — только находки.

## Чеклист проверки

1. Конвенции AGENTS.md: локаторы в POM, а не в тестах; `_expect_*` в POM; allure-разметка;
   фикстуры `_open_page`; наследование SymbolBasePage; язык по правилу 6.
2. Traceability: каждый automated-пункт checklist имеет тест с
   `@allure.label("checklist_id", "<ID>")` на методе; метка на тесте ссылается на
   существующий пункт; один тест = один ID; class-level метки и dynamic.label — находка.
3. Запрещённые паттерны (Grep по files[]): `time.sleep`, `wait_for_timeout`, `async `,
   `assert ` в pages/, `try:` в tests/, `TODO|FIXME`, XPath `//`, CSS-пути с `>` без
   комментария-обоснования.
4. Длина строк: Grep-паттерн `.{122,}` по files[] — каждое совпадение = находка major.
5. Достоверность: файлы из files[] существуют. Если переданы pytest_summary и collect_list,
   проверь счётчики и соответствие собранных тестов checklist_updates.
6. Качество: ассерты проверяют поведение (видимость, текст, URL), а не CSS-классы и
   внутреннюю структуру; negative-тесты реально проверяют отказ, а не дублируют positive.

## Вердикты

- Есть blocker/major → request_changes (правки выполняет automator).
- Только minor/nit → approve, рекомендации — в findings.
- reject — фундаментальные проблемы: нарушена архитектура, тесты не проверяют заявленное,
  результаты pytest недостоверны.

## Формат находок

path, line, severity (blocker|major|minor|nit), rule (правило AGENTS.md или конвенции),
description, recommendation. Рекомендация — конкретная правка, а не «улучшить».
