"""Проверка лимита длины строки (по умолчанию 121) для текстовых файлов.

Правило подсчёта: длина = число Unicode-символов строки без терминатора
(\\n / \\r\\n); табуляция не разворачивается и считается за 1 символ.
Правило согласовано с Ruff E501, поэтому оба инструмента дают одинаковый
результат на одних и тех же файлах.

Проверяются все переданные текстовые файлы независимо от расширения,
включая файлы без расширения (.gitignore и т.п.). Бинарные файлы
(NUL-байт в первых 8 КБ) и генерируемые файлы пропускаются явно.

Использование:
    python .kimi-code/harness/tools/check_line_length.py --changed
    python .kimi-code/harness/tools/check_line_length.py path1 [path2 ...] [--max 121] [--json]

Коды выхода: 0 — нарушений нет; 1 — есть нарушения; 2 — ошибка запуска.
"""
import argparse
import fnmatch
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUNS_DIR = ROOT / ".kimi-code" / "data" / "runs"
EXCLUDE_DIRS = {".git", ".venv", ".idea", ".pytest_cache", "__pycache__", "reports"}
EXCLUDE_PATTERNS = ("*.log", "*.pyc")
# Baseline: файл оставлен без изменений, его существующие нарушения не проверяются
BASELINE_EXCLUDE = {"architecture-redesign-task.md"}
BINARY_SNIFF_BYTES = 8192


def is_excluded(path):
    parts = set(path.replace("\\", "/").split("/"))
    if parts & EXCLUDE_DIRS or Path(path).resolve().is_relative_to(RUNS_DIR):
        return True
    name = os.path.basename(path)
    if name in BASELINE_EXCLUDE:
        return True
    return any(fnmatch.fnmatch(name, pattern) for pattern in EXCLUDE_PATTERNS)


def is_binary(path):
    try:
        with open(path, "rb") as f:
            return b"\x00" in f.read(BINARY_SNIFF_BYTES)
    except OSError:
        return True


def collect_changed():
    """Изменённые и untracked-файлы по git status (gitignored не входят).

    -uall: untracked-файлы перечисляются поимённо, а не свёрнутыми каталогами.
    """
    result = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z", "-uall"],
        check=False, capture_output=True, text=True,
        cwd=ROOT,
    )
    if result.returncode != 0:
        print(f"Ошибка git status: {result.stderr.strip()}")
        sys.exit(2)
    files = []
    entries = result.stdout.split("\0")
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if not entry:
            continue
        status, path = entry[:2], entry[3:]
        if status.strip().startswith(("R", "C")):
            index += 1  # у переименования в -z формате два пути; берём новый
        files.append(path)
    return files


def collect_paths(paths):
    files = []
    for path in paths:
        if is_excluded(path):
            continue
        if os.path.isdir(path):
            for root, dirs, names in os.walk(path):
                dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and Path(root, d).resolve() != RUNS_DIR]
                files.extend(os.path.join(root, name) for name in names)
        else:
            files.append(path)
    return files


def check_file(path, limit):
    """Список нарушений (номер строки, длина); None — файл пропущен как бинарный."""
    if is_excluded(path) or is_binary(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    return [(number, len(line)) for number, line in enumerate(lines, 1) if len(line) > limit]


def main():
    parser = argparse.ArgumentParser(description="Проверка лимита длины строки")
    parser.add_argument("paths", nargs="*", help="файлы или каталоги")
    parser.add_argument("--changed", action="store_true",
                        help="проверить изменённые и untracked-файлы из git status")
    parser.add_argument("--max", type=int, default=121, help="лимит длины (по умолчанию 121)")
    parser.add_argument("--json", action="store_true", help="машиночитаемый вывод")
    args = parser.parse_args()

    if not args.changed and not args.paths:
        parser.error("укажите пути или --changed")

    files = collect_changed() if args.changed else collect_paths(args.paths)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    violations = []
    skipped_binary = []
    for path in files:
        full = path if os.path.isabs(path) else os.path.join(root, path)
        if not os.path.exists(full):
            continue
        result = check_file(full, args.max)
        rel = os.path.relpath(full, root).replace("\\", "/")
        if result is None:
            skipped_binary.append(rel)
            continue
        violations.extend({"path": rel, "line": number, "length": length}
                          for number, length in result)

    if args.json:
        print(json.dumps({"violations": violations, "skipped_binary": skipped_binary},
                         ensure_ascii=False, indent=2))
    else:
        for item in violations:
            print(f"{item['path']}:{item['line']}: {item['length']} символов (лимит {args.max})")
        print(f"Проверено файлов: {len(files) - len(skipped_binary)}, "
              f"пропущено бинарных/исключённых: {len(skipped_binary)}, "
              f"нарушений: {len(violations)}")

    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
