"""Сверка checklist ↔ автотесты: AST-метки checklist_id + pytest --collect-only.

Scope:
- Strict — checklist'и, переданные через --checklist: для них выполняется полная
  двусторонняя проверка 1:1 (пункт указывает на функцию, функция — на пункт).
- Known — все канонические .kimi-code/data/checklists/**/*.json: нужны, чтобы распознавать
  существующие ID и выявлять дубли между target-группами. Метка, ссылающаяся на
  ID из known scope (чужая target-группа), — не unknown-checklist-id и не
  проходит проверку связок здесь (её проверит run своей группы).

Каноническая форма метки (единственная допустимая):
    @allure.label("checklist_id", "<TICKER>-<TAB>-NNN")   # на тест-методе

Использование:
    python .kimi-code/harness/tools/check_traceability.py [--checklist path ...] [--tests-dir tests]
                                       [--json] [--render-md path] [--strict-all]

Коды выхода: 0 — нет ERROR; 1 — есть ERROR; 2 — ошибка запуска.
"""
import argparse
import ast
import glob
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[3])
COLLECT_RE = re.compile(r"^[^\s]+\.py::[^\s\[]+(\[.*\])?$")
PARAM_SUFFIX_RE = re.compile(r"\[.*\]$")


def normalize_nodeid(nodeid):
    return nodeid.replace("\\", "/").lstrip("./")


def label_call_kind(node):
    """Классификация вызова в декораторе/теле: 'label', 'dynamic_label', 'from_import_label', None."""
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr == "label":
        value = func.value
        if isinstance(value, ast.Name) and value.id == "allure":
            return "label"
        if (isinstance(value, ast.Attribute) and value.attr == "dynamic"
                and isinstance(value.value, ast.Name) and value.value.id == "allure"):
            return "dynamic_label"
    if isinstance(func, ast.Name) and func.id == "label":
        return "from_import_label"
    return None


def is_checklist_first_arg(node):
    return (node.args and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == "checklist_id")


def extract_ids(decorators, context, errors):
    """ID из декораторов функции; нарушения конвенции — в errors."""
    ids = []
    for dec in decorators:
        kind = label_call_kind(dec)
        if kind is None:
            continue
        if not is_checklist_first_arg(dec):
            continue  # метка с другим именем — не наша, игнорируем
        canonical = (
            kind == "label"
            and len(dec.args) == 2
            and not dec.keywords
            and isinstance(dec.args[1], ast.Constant)
            and isinstance(dec.args[1].value, str)
        )
        if canonical:
            ids.append(dec.args[1].value)
        else:
            errors.append(("label-form",
                           (f"{context}: недопустимая форма метки checklist_id; "
                            f"используйте @allure.label(\"checklist_id\", \"<ID>\") с константами")))
    return ids


def scan_function_body(node, context, errors):
    """allure.dynamic.label(\"checklist_id\", ...) в теле теста — запрещённая форма."""
    for child in ast.walk(node):
        if label_call_kind(child) == "dynamic_label" and is_checklist_first_arg(child):
            errors.append(("label-form",
                           (f"{context}: allure.dynamic.label для checklist_id запрещён; "
                            f"только декоратор на тест-методе")))


def scan_tests(tests_dir):
    """AST-скан: ast_map {function_nodeid: checklist_id}, все тест-функции, ошибки."""
    ast_map = {}
    all_functions = []
    errors = []
    for path in sorted(glob.glob(os.path.join(tests_dir, "**", "*.py"), recursive=True)):
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        try:
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=rel)
        except (OSError, SyntaxError) as exc:
            errors.append(("parse-error", f"{rel}: не удалось распарсить: {exc}"))
            continue

        def handle_function(node, prefix, file_rel):
            context = f"{file_rel}:{node.lineno}"
            ids = extract_ids(node.decorator_list, context, errors)
            scan_function_body(node, context, errors)
            nodeid = f"{prefix}::{node.name}"
            all_functions.append(nodeid)
            if len(ids) > 1:
                errors.append(("duplicate-label",
                               f"{context}: {len(ids)} метки checklist_id на одной функции; один тест = один ID"))
            elif ids:
                ast_map[nodeid] = ids[0]

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                handle_function(node, rel, rel)
            elif isinstance(node, ast.ClassDef):
                class_ids = extract_ids(node.decorator_list, f"{rel}:{node.lineno}", errors)
                if class_ids:
                    errors.append(("label-scope",
                                   (f"{rel}:{node.lineno}: checklist_id на классе запрещён; "
                                    f"метка задаётся на каждом тест-методе")))
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name.startswith("test_"):
                        handle_function(child, f"{rel}::{node.name}", rel)
    return ast_map, all_functions, errors


def collect_nodeids():
    """Function-nodeid из pytest --collect-only (суффиксы параметризации сняты)."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-o", "addopts="],
        check=False, capture_output=True, text=True, cwd=ROOT,
    )
    if result.returncode != 0:
        tail = "\n".join(result.stderr.strip().splitlines()[-10:])
        return None, tail
    nodeids = set()
    for line in result.stdout.splitlines():
        line = line.strip()
        if COLLECT_RE.match(line):
            nodeids.add(normalize_nodeid(PARAM_SUFFIX_RE.sub("", line)))
    return nodeids, None


def load_checklist(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def target_key(data):
    target = data.get("target", {})
    return (target.get("ticker", "?"), target.get("tab", "?"))


def main():
    parser = argparse.ArgumentParser(description="Traceability: checklist ↔ тесты")
    parser.add_argument("--checklist", action="append", default=[],
                        help="checklist strict scope (можно несколько раз)")
    parser.add_argument("--tests-dir", default="tests", help="каталог тестов (по умолчанию tests)")
    parser.add_argument("--json", action="store_true", help="машиночитаемый вывод")
    parser.add_argument("--render-md", metavar="PATH", help="записать markdown-таблицу в файл")
    parser.add_argument("--strict-all", action="store_true",
                        help="legacy-тесты без меток считать ошибками (по умолчанию выключено)")
    args = parser.parse_args()

    errors = []    # (code, message)
    warnings = []  # (code, message)

    strict_paths = [os.path.abspath(p) for p in args.checklist]
    known_paths = set(strict_paths)
    for path in glob.glob(os.path.join(ROOT, ".kimi-code", "data", "checklists", "**", "*.json"), recursive=True):
        known_paths.add(os.path.abspath(path))

    strict_docs = []
    known_docs = []
    for path in sorted(known_paths):
        try:
            data = load_checklist(path)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(("parse-error", f"{path}: не удалось прочитать checklist: {exc}"))
            continue
        known_docs.append((path, data))
        if path in strict_paths:
            strict_docs.append((path, data))

    # Группы по target: одна группа = канонический файл + его run-версии (не дубли).
    groups = defaultdict(lambda: {"strict": [], "known": []})
    for path, data in known_docs:
        entry = groups[target_key(data)]
        entry["known"].append((path, data))
        if path in strict_paths:
            entry["strict"].append((path, data))

    # duplicate-id внутри одного файла и между разными target-группами
    id_groups = defaultdict(set)
    for key, entry in groups.items():
        for path, data in entry["known"]:
            seen = set()
            for item in data.get("items", []):
                item_id = item.get("id", "?")
                if item_id in seen:
                    errors.append(("duplicate-id", f"{path}: ID {item_id} повторяется в файле"))
                seen.add(item_id)
                id_groups[item_id].add(key)
    for item_id, keys in sorted(id_groups.items()):
        if len(keys) > 1:
            pretty = ", ".join(f"{ticker}/{tab}" for ticker, tab in sorted(keys))
            errors.append(("duplicate-id", f"ID {item_id} встречается в разных target-группах: {pretty}"))

    # canonical-item-lost: run-версия обязана содержать все ID канонического checklist
    for key, entry in groups.items():
        if entry["strict"] and entry["known"]:
            strict_ids = {item.get("id") for _, data in entry["strict"] for item in data.get("items", [])}
            for path, data in entry["known"]:
                if path in strict_paths:
                    continue
                for item in data.get("items", []):
                    if item.get("id") not in strict_ids:
                        errors.append(("canonical-item-lost",
                                       (f"{path}: ID {item.get('id')} канонического checklist "
                                        f"отсутствует в run-версии группы {key[0]}/{key[1]}")))

    # AST-скан и collect-only
    ast_map, all_functions, ast_errors = scan_tests(os.path.join(ROOT, args.tests_dir))
    errors.extend(ast_errors)
    collected, collect_error = collect_nodeids()
    if collected is None:
        errors.append(("collection-failed", f"pytest --collect-only упал:\n{collect_error}"))
        collected = set()

    # item_map strict scope: id → (test, status, источник)
    item_map = {}
    for path, data in strict_docs:
        for item in data.get("items", []):
            automation = item.get("automation", {})
            item_map[item.get("id")] = (
                normalize_nodeid(automation.get("test", "")) if automation.get("test") else "",
                automation.get("status", "?"), path,
            )

    # Прямые проверки strict scope: пункт → функция
    for item_id, (test, status, path) in sorted(item_map.items()):
        if status != "automated":
            continue
        if not test:
            errors.append(("automated-without-test", f"{path}: пункт {item_id} automated без test"))
            continue
        if test not in collected:
            errors.append(("broken-link", f"{path}: пункт {item_id} → {test}: тест не собран pytest"))
            continue
        if test not in ast_map:
            errors.append(("label-missing", f"{path}: пункт {item_id} → {test}: на функции нет метки checklist_id"))
            continue
        if ast_map[test] != item_id:
            errors.append(("binding-mismatch",
                           f"{path}: пункт {item_id} → {test}, но на функции метка {ast_map[test]}"))

    # Обратные проверки: функция → пункт (только для ID strict scope; known — не ошибка)
    known_ids = set(id_groups)
    for nodeid, item_id in sorted(ast_map.items()):
        if item_id in item_map:
            test, status, path = item_map[item_id]
            if test != nodeid:
                errors.append(("binding-mismatch",
                               f"{nodeid}: метка {item_id}, но пункт ссылается на {test or '∅'} ({path})"))
            elif status != "automated":
                errors.append(("binding-mismatch",
                               f"{nodeid}: метка {item_id} на тесте, но пункт в статусе {status} ({path})"))
        elif item_id not in known_ids:
            errors.append(("unknown-checklist-id",
                           f"{nodeid}: метка {item_id} отсутствует во всех известных checklist'ах"))

    # Предупреждения и legacy
    for nodeid in sorted(set(ast_map) - collected):
        warnings.append(("not-collected", f"{nodeid}: функция с меткой не собрана pytest"))
    legacy = sorted(set(all_functions) - set(ast_map))
    if args.strict_all:
        errors.extend(("legacy-unmapped", f"{nodeid}: тест без checklist_id") for nodeid in legacy)

    # Отчёт
    result = {
        "errors": [{"code": code, "message": msg} for code, msg in errors],
        "warnings": [{"code": code, "message": msg} for code, msg in warnings],
        "legacy": legacy,
        "stats": {
            "strict_checklists": len(strict_docs),
            "known_checklists": len(known_docs),
            "labeled_tests": len(ast_map),
            "collected_tests": len(collected),
            "legacy_tests": len(legacy),
        },
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("=== check_traceability ===")
        print(f"Strict scope: {len(strict_docs)} checklist; known scope: {len(known_docs)}")
        print(f"Тестов с меткой: {len(ast_map)}; собрано pytest: {len(collected)}; legacy: {len(legacy)}")
        for code, msg in errors:
            print(f"ERROR [{code}] {msg}")
        for code, msg in warnings:
            print(f"WARN  [{code}] {msg}")
        if legacy and not args.json:
            print("Legacy (без checklist_id, не ошибка):")
            for nodeid in legacy:
                print(f"  - {nodeid}")
        print(f"Итог: {'FAILED' if errors else 'OK'}")

    if args.render_md:
        lines = ["| Checklist ID | Тест | Статус |", "|---|---|---|"]
        for item_id, (test, status, _path) in sorted(item_map.items()):
            lines.append(f"| {item_id} | {test or '—'} | {status} |")
        lines.append(f"| legacy | {len(legacy)} тестов без меток | — |")
        with open(args.render_md, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
