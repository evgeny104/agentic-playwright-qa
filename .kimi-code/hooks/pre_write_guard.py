"""PreToolUse-хук: блокирует Edit/Write защищённых файлов проекта.

Коды выхода по контракту хуков Kimi Code: 0 — разрешить, 2 — блокировать
(причина уходит в контекст через stderr), прочие ошибки — fail-open.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import project_root, read_payload, target_path

PROTECTED = {
    "conftest.py",
    "pytest.ini",
    "screenshot_store.py",
    "requirements.txt",
}


def main():
    payload = read_payload()
    root = project_root(payload)
    if root is None:
        return 0
    rel = target_path(payload, root)
    if rel in PROTECTED:
        print(
            f"Файл {rel} защищён правилами проекта (AGENTS.md, «Защищённые файлы»). "
            "Изменение возможно только после явного согласования с пользователем: "
            "попроси пользователя внести правку самостоятельно или подтвердить снятие защиты.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
