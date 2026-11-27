---
name: pw-page-analysis
description: Методика исследования страницы — DOM-инвентарь, состояния, сценарии, артефакт analysis.json
whenToUse: При анализе страницы перед проектированием тестов (агент page-analyst)
---

# Анализ страницы

## Инструмент

Скрипт инвентаря лежит рядом с этим файлом:

```bash
python "${KIMI_SKILL_DIR}/scripts/dom_inventory.py" <url> --out <output_dir>/dom_inventory.json
```

Запуск headless, вне pytest — `--headed` из pytest.ini не влияет. Выход: JSON с url,
final_url, title, elements[] (id, kind, name, selector_hint, states) и notes.
Kinds: link, button, input, heading, table, form, image.

## Что зафиксировать в analysis.json

Схема — `tools/schemas/analysis.schema.json` (additionalProperties=false, строго):

- page: title и final_url из инвентаря (final_url важен при редиректах);
- elements: только значимые для тестов элементы; selector_hint — из инвентаря, приоритет
  role+name (правило локаторов AGENTS.md); states — visible/enabled;
- scenarios: sc-NN, kind positive|negative, description, связь с elements; negative-сценарии
  выводи из ограничений элементов (обязательность, формат, границы значений);
- dependencies: внешние зависимости (живые котировки, ответы API сайта, время загрузки);
- limitations: что не удалось исследовать и почему.

## Ограничения

- Инвентарь — снимок на момент запуска; динамические данные (цены, объёмы) фиксируй
  как «изменчивые», не как конкретные значения.
- Точечные playwright-скрипты — только для состояний, недоступных инвентарю (hover, ввод,
  появление по клику).
- Не копируй артефакты из других запусков: run_id в analysis.json — из входа оркестратора.
