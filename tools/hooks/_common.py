"""Общие helpers для хуков Kimi Code (чтение payload, границы проекта).

Хуки прописаны в пользовательском config.toml и срабатывают во всех
проектах, поэтому каждый хук обязан завершаться молча (exit 0), если
текущий каталог не является этим проектом или путь вне его границ.
"""
import json
import os
import sys

PROJECT_MARKER = "screenshot_store.py"

# Kimi Code читает stdout/stderr хука как UTF-8; консоль Windows по умолчанию
# отдаёт cp1251/cp866, поэтому потоки переводим в UTF-8 принудительно.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass


def read_payload():
    """Разобрать JSON-payload хука из stdin; при любой ошибке — None (fail-open)."""
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else None
    except (OSError, ValueError):
        return None


def project_root(payload):
    """Корень проекта, если cwd сессии — этот проект; иначе None."""
    cwd = (payload or {}).get("cwd") or os.getcwd()
    cwd = os.path.abspath(cwd)
    if os.path.isfile(os.path.join(cwd, PROJECT_MARKER)):
        return cwd
    return None


def target_path(payload, root):
    """Относительный путь целевого файла Edit/Write; None, если файл вне проекта."""
    path = ((payload or {}).get("tool_input") or {}).get("path")
    if not path:
        return None
    full = path if os.path.isabs(path) else os.path.join(root, path)
    full = os.path.abspath(full)
    if os.path.commonpath([full, root]) != root:
        return None
    return os.path.relpath(full, root).replace("\\", "/")
