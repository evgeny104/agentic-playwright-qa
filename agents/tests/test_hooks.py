"""Тесты хуков Kimi Code (.kimi-code/hooks/).

Хуки — отдельные процессы по контракту Kimi Code, поэтому тестируем их как
чёрный ящик: JSON на stdin, exit code и stderr/stdout наружу.
"""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOKS_DIR = os.path.join(ROOT, ".kimi-code", "hooks")


def run_hook(script, payload, event="PreToolUse", cwd=ROOT):
    if payload is not None:
        payload = {"hook_event_name": event, "cwd": cwd, "tool_input": {"path": payload}}
    return subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, script)],
        input=json.dumps(payload) if payload is not None else "не json",
        check=False, capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=30,
    )


class TestPreWriteGuard:
    @pytest.mark.parametrize("path", ["conftest.py", "pytest.ini", "screenshot_store.py",
                                      "requirements.txt"])
    def test_blocks_protected_files(self, path):
        result = run_hook("pre_write_guard.py", path)
        assert result.returncode == 2
        assert "защищён" in result.stderr

    def test_allows_regular_file(self):
        result = run_hook("pre_write_guard.py", "pages/tsla/tsla_page.py")
        assert result.returncode == 0
        assert result.stderr == ""

    def test_ignores_foreign_project(self, tmp_path):
        result = run_hook("pre_write_guard.py", "conftest.py", cwd=str(tmp_path))
        assert result.returncode == 0

    def test_fail_open_on_garbage_stdin(self):
        result = run_hook("pre_write_guard.py", None)
        assert result.returncode == 0


class TestPostWriteLint:
    @pytest.fixture
    def bad_file(self):
        path = os.path.join(ROOT, "agents", "tests", "_tmp_lint_target.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write("import time\n\ntime.sleep(1)  # TODO убрать\n")
        yield "agents/tests/_tmp_lint_target.py"
        os.unlink(path)

    def test_reports_violations(self, bad_file):
        result = run_hook("post_write_lint.py", bad_file, event="PostToolUse")
        assert result.returncode == 0
        assert "[post-write-lint]" in result.stdout
        assert "sleep" in result.stdout
        assert "TODO" in result.stdout

    def test_silent_on_clean_file(self):
        result = run_hook("post_write_lint.py", "agents/tools/check_line_length.py", event="PostToolUse")
        assert result.returncode == 0
        assert result.stdout == ""

    def test_ignores_foreign_project(self, tmp_path):
        result = run_hook("post_write_lint.py", "tests/x.py", event="PostToolUse",
                          cwd=str(tmp_path))
        assert result.returncode == 0
        assert result.stdout == ""
