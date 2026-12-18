"""Валидация JSON-артефактов пайплайна по подмножеству JSON Schema.

Поддерживаемые ключевые слова схемы: type, required, properties, items, enum,
pattern, minItems, additionalProperties. Встреченное неподдерживаемое ключевое
слово — ошибка валидатора (fail loud), а не молчаливый пропуск.

Использование:
    python .kimi-code/harness/tools/validate_artifact.py <artifact.json> --schema <schema.json>

Коды выхода: 0 — артефакт валиден; 1 — есть ошибки валидации; 2 — ошибка
чтения файлов или схемы.
"""
import argparse
import json
import re
import sys

SUPPORTED_KEYWORDS = {
    "type", "required", "properties", "items", "enum", "pattern",
    "minItems", "additionalProperties",
}

TYPE_CHECKS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def validate(instance, schema, path="$"):
    """Возвращает список строк-ошибок; пустой список — артефакт валиден."""
    errors = []
    unknown = set(schema) - SUPPORTED_KEYWORDS
    if unknown:
        return [f"{path}: неподдерживаемые ключевые слова схемы: {sorted(unknown)}"]

    expected_type = schema.get("type")
    if expected_type is not None and not TYPE_CHECKS[expected_type](instance):
        return [f"{path}: ожидался тип {expected_type}, получено {type(instance).__name__}"]

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: значение {instance!r} вне enum {schema['enum']}")

    if "pattern" in schema and isinstance(instance, str) and not re.search(schema["pattern"], instance):
        errors.append(f"{path}: значение {instance!r} не соответствует pattern {schema['pattern']}")

    if isinstance(instance, dict):
        for field in schema.get("required", []):
            if field not in instance:
                errors.append(f"{path}: отсутствует обязательное поле '{field}'")
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                errors.extend(validate(value, properties[key], f"{path}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: недопустимое поле '{key}'")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: элементов {len(instance)} < minItems {schema['minItems']}")
        item_schema = schema.get("items")
        if item_schema is not None:
            for index, item in enumerate(instance):
                errors.extend(validate(item, item_schema, f"{path}[{index}]"))

    return errors


def main():
    parser = argparse.ArgumentParser(description="Валидация JSON-артефакта по схеме")
    parser.add_argument("artifact", help="путь к JSON-артефакту")
    parser.add_argument("--schema", required=True, help="путь к JSON Schema")
    args = parser.parse_args()

    try:
        with open(args.artifact, encoding="utf-8") as f:
            instance = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Ошибка чтения артефакта {args.artifact}: {exc}")
        return 2

    try:
        with open(args.schema, encoding="utf-8") as f:
            schema = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Ошибка чтения схемы {args.schema}: {exc}")
        return 2

    errors = validate(instance, schema)
    if errors:
        print(f"Артефакт {args.artifact} НЕ валиден ({len(errors)} ошибок):")
        for error in errors:
            print(f"  {error}")
        return 1

    print(f"Артефакт {args.artifact} валиден по схеме {args.schema}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
