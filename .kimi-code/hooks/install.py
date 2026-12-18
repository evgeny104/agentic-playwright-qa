"""Установка хуков проекта в пользовательский config.toml Kimi Code.

Запуск после клонирования репозитория:

    python .kimi-code/hooks/install.py

Скрипт добавляет недостающие [[hooks]] и обновляет старые пути этой копии проекта
в $KIMI_CODE_HOME/config.toml (по умолчанию ~/.kimi-code/config.toml).
Перед заменой проверяет новый конфиг и сохраняет резервную копию существующего.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: F401 — переводит stdout/stderr в UTF-8 для Windows-консоли

HOOK_NAMES = ("pre_write_guard.py", "post_write_lint.py")
EVENTS = {"pre_write_guard.py": ("PreToolUse", 10), "post_write_lint.py": ("PostToolUse", 15)}
MATCHER = "^(Edit|Write)$"
HOOK_HEADER = re.compile(r"^\[\[\s*hooks\s*\]\](?:\s*#.*)?$")
COMMAND_LINE = re.compile(r"""^[ \t]*command[ \t]*=[ \t]*(?P<value>"(?:[^"\\]|\\.)*"|'[^']*')""")


def project_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def config_path():
    home = os.environ.get("KIMI_CODE_HOME") or os.path.join(os.path.expanduser("~"), ".kimi-code")
    return os.path.join(home, "config.toml")


def to_forward(path):
    return path.replace("\\", "/")


def render_hooks(root, names=HOOK_NAMES):
    python = to_forward(sys.executable)
    lines = [
        "",
        "# Хуки проекта agentic-playwright-qa: скрипты сами завершаются молча (exit 0),",
        "# если сессия открыта в другом проекте (проверка маркера screenshot_store.py).",
    ]
    for name in names:
        event, timeout = EVENTS[name]
        script = to_forward(os.path.join(root, ".kimi-code", "hooks", name))
        command = json.dumps(f'"{python}" "{script}"', ensure_ascii=False)
        lines += [
            "[[hooks]]",
            f'event = "{event}"',
            f'matcher = "{MATCHER}"',
            f"command = {command}",
            f"timeout = {timeout}",
            "",
        ]
    return "\n".join(lines) + "\n"


def path_in_command(path):
    path = to_forward(path)
    parts = [re.escape(part) for part in path.split("/")]
    expression = r"(?<![^\s\"'])" + r"[/\\]".join(parts) + r"(?=$|[\s\"'])"
    return re.compile(expression, re.IGNORECASE if os.name == "nt" else 0)


def update_hooks(content, root):
    previous = {name: path_in_command(os.path.join(root, "tools", "hooks", name)) for name in HOOK_NAMES}
    current = {name: to_forward(os.path.join(root, ".kimi-code", "hooks", name)) for name in HOOK_NAMES}
    lines = []
    in_hooks = False
    for line in content.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("["):
            in_hooks = bool(HOOK_HEADER.fullmatch(stripped))
        match = COMMAND_LINE.match(line) if in_hooks else None
        if match:
            command = tomllib.loads("command = " + match["value"])["command"]
            updated = command
            for name in HOOK_NAMES:
                updated = previous[name].sub(current[name], updated)
            if updated != command:
                value = json.dumps(updated, ensure_ascii=False)
                line = line[:match.start("value")] + value + line[match.end("value"):]
        lines.append(line)
    updated = "".join(lines)
    commands = [hook["command"] for hook in tomllib.loads(updated).get("hooks", []) if "command" in hook]
    if any(pattern.search(command) for pattern in previous.values() for command in commands):
        raise ValueError("Не удалось обновить старую команду хука. Проверьте раздел [[hooks]].")
    missing = [name for name, path in current.items()
               if not any(path_in_command(path).search(command) for command in commands)]
    if missing:
        updated += "\n" + render_hooks(root, missing)
        tomllib.loads(updated)
    return updated


def save_config(config, original, updated):
    config.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=config.parent, prefix=".hooks-", suffix=".toml", delete=False) as stream:
        candidate = Path(stream.name)
    try:
        candidate.write_bytes(updated.encode("utf-8"))
        kimi = shutil.which("kimi")
        if kimi:
            result = subprocess.run([kimi, "doctor", "config", str(candidate)], check=False, timeout=30)
            if result.returncode:
                print("Kimi отклонил обновлённый конфиг. Исходный файл сохранён.")
                return 1
        else:
            print("Kimi не найден в PATH. Синтаксис TOML проверен локально.")
        latest = config.read_bytes() if config.exists() else None
        if latest != original:
            print("Конфиг изменился во время установки. Запустите установщик повторно.")
            return 1
        if original is not None:
            backup = config.with_name(f"{config.name}.{time.time_ns()}.bak")
            shutil.copy2(config, backup)
            shutil.copymode(config, candidate)
            print(f"Бэкап текущего конфига: {backup}")
        candidate.replace(config)
    finally:
        candidate.unlink(missing_ok=True)
    return 0


def main():
    config = Path(config_path()).resolve()
    try:
        original = config.read_bytes() if config.exists() else None
        content = original.decode("utf-8") if original is not None else ""
        tomllib.loads(content)
        updated = update_hooks(content, project_root())
        if updated == content:
            print(f"Хуки уже установлены в {config}.")
            return 0
        if save_config(config, original, updated):
            return 1
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Не удалось обновить конфиг Kimi: {exc}", file=sys.stderr)
        return 1
    print(f"Хуки обновлены в {config}. При отключённом отслеживании выполни /reload.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
