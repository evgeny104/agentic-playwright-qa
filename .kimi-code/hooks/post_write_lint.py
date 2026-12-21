"""PostToolUse-хук: проверяет записанный файл на правила проекта.

Замечания печатаются в stdout и уходят в контекст агента; хук ничего не
блокирует (PostToolUse не умеет блокировать) и всегда завершается с кодом 0.

Проверки для *.py в pages/, tests/, .kimi-code/:
- ruff check (конфиг ruff.toml проекта);
- запрещённые паттерны AGENTS.md (sleep, async-API, TODO/FIXME, XPath);
- в Page Object (pages/**): голый expect(...), голый assert;
- длина строки <= 121 (табуляция = 1 символ).

Для *.md в .kimi-code/, AGENTS.md и *.json в .kimi-code/data/checklists/ — только
длина строки. Рабочие артефакты .kimi-code/data/runs/ проверяются Runner.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import project_root, read_payload, target_path

MAX_LINE = 121
PY_LINT_DIRS = ("pages/", "tests/", ".kimi-code/")
RUNS_PREFIX = ".kimi-code/data/runs/"

BANNED_PATTERNS = [
    (re.compile(r"\btime\.sleep\(|wait_for_timeout\("),
     "запрещены sleep/wait_for_timeout — только web-first assertions (правило 2)"),
    (re.compile(r"\basync\s+def\b|\basync_playwright\b|\basyncio\."),
     "запрещён async-API Playwright (правило 9)"),
    (re.compile(r"#\s*(TODO|FIXME)\b"),
     "запрещены комментарии TODO/FIXME (правило 9)"),
    (re.compile(r"\blocator\(\s*[\"'](//|xpath=)"),
     "XPath запрещён без комментария-обоснования (правило 1)"),
]

POM_PATTERNS = [
    (re.compile(r"^\s*expect\("),
     "в Page Object запрещён голый expect(...) — только self._expect_* (правило 1 жёстких)"),
    (re.compile(r"^\s*assert\s"),
     "в Page Object запрещён голый assert — оборачивай в AssertionError через _expect_* (правило 9)"),
]


def check_line_length(full, rel):
    findings = []
    try:
        with open(full, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return findings
    for number, line in enumerate(lines, 1):
        if len(line) > MAX_LINE:
            findings.append(f"{rel}:{number}: строка длиннее {MAX_LINE} символов ({len(line)})")
    return findings


def check_patterns(full, rel, is_pom):
    findings = []
    try:
        with open(full, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return findings
    patterns = BANNED_PATTERNS + POM_PATTERNS if is_pom else BANNED_PATTERNS
    for number, line in enumerate(lines, 1):
        for pattern, message in patterns:
            if pattern.search(line):
                findings.append(f"{rel}:{number}: {message}")
    return findings


def check_ruff(root, rel):
    result = subprocess.run(
        [sys.executable, "-m", "ruff", "check", rel, "--output-format=concise"],
        check=False, capture_output=True, text=True, cwd=root, timeout=30,
    )
    if result.returncode == 0:
        return []
    lines = (result.stdout or "").strip().splitlines()
    return [line for line in lines
            if line and not line.startswith(("Found ", "[*] "))]


def main():
    payload = read_payload()
    root = project_root(payload)
    if root is None:
        return 0
    rel = target_path(payload, root)
    if rel is None or not os.path.isfile(os.path.join(root, rel)):
        return 0

    findings = []
    normalized = rel.replace("\\", "/")
    if normalized.startswith(RUNS_PREFIX):
        return 0
    if normalized.endswith(".py") and normalized.startswith(PY_LINT_DIRS):
        findings += check_line_length(os.path.join(root, rel), normalized)
        findings += check_patterns(os.path.join(root, rel), normalized,
                                   is_pom=normalized.startswith("pages/"))
        findings += check_ruff(root, normalized)
    elif normalized.startswith(".kimi-code/") or normalized == "AGENTS.md":
        findings += check_line_length(os.path.join(root, rel), normalized)

    if findings:
        print("[post-write-lint] Нарушены правила проекта, исправь до продолжения:")
        for line in findings[:20]:
            print(f"  {line}")
        if len(findings) > 20:
            print(f"  ... и ещё {len(findings) - 20}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
