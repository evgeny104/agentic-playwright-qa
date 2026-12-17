"""Установка хуков проекта в пользовательский config.toml Kimi Code.

Запуск после клонирования репозитория:

    python .kimi-code/hooks/install.py

Скрипт дописывает блок [[hooks]] с абсолютными путями текущей машины в
$KIMI_CODE_HOME/config.toml (по умолчанию ~/.kimi-code/config.toml).
Идемпотентен: повторный запуск сообщает, что хуки уже установлены.
Перед изменением создаёт timestamped-бэкап конфига, после — проверяет
результат через `kimi doctor config` (если kimi доступен в PATH).
"""
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: F401 — переводит stdout/stderr в UTF-8 для Windows-консоли

MARKERS = (".kimi-code/hooks/pre_write_guard.py", "tools/hooks/pre_write_guard.py")
HOOK_NAMES = ("pre_write_guard.py", "post_write_lint.py")
EVENTS = {"pre_write_guard.py": ("PreToolUse", 10), "post_write_lint.py": ("PostToolUse", 15)}
MATCHER = "^(Edit|Write)$"


def project_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def config_path():
    home = os.environ.get("KIMI_CODE_HOME") or os.path.join(os.path.expanduser("~"), ".kimi-code")
    return os.path.join(home, "config.toml")


def to_forward(path):
    return path.replace("\\", "/")


def render_hooks(root):
    python = to_forward(sys.executable)
    lines = [
        "",
        "# Хуки проекта agentic-playwright-qa: скрипты сами завершаются молча (exit 0),",
        "# если сессия открыта в другом проекте (проверка маркера screenshot_store.py).",
    ]
    for name in HOOK_NAMES:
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
    return "\n".join(lines)


def main():
    root = project_root()
    config = config_path()

    if os.path.isfile(config):
        with open(config, encoding="utf-8") as f:
            content = f.read()
    else:
        content = ""
        os.makedirs(os.path.dirname(config), exist_ok=True)

    if any(marker in content for marker in MARKERS):
        print(f"Хуки уже установлены в {config} — ничего не делаю.")
        return 0

    if content:
        backup = f"{config}.{time.strftime('%Y%m%d-%H%M%S')}.bak"
        shutil.copyfile(config, backup)
        print(f"Бэкап текущего конфига: {backup}")

    with open(config, "a", encoding="utf-8", newline="\n") as f:
        f.write(render_hooks(root))
    print(f"Хуки дописаны в {config}")

    kimi = shutil.which("kimi")
    if kimi:
        result = subprocess.run([kimi, "doctor", "config", config], check=False)
        if result.returncode != 0:
            print("kimi doctor сообщил об ошибке — восстанови конфиг из бэкапа.")
            return 1
    else:
        print("kimi не найден в PATH — валидация пропущена, проверь конфиг вручную.")

    print("Готово. Перезапусти сессию Kimi Code или выполни /reload.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
