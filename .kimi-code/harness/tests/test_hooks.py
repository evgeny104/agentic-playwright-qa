"""Тесты хуков Kimi Code (.kimi-code/hooks/).

Хуки — отдельные процессы по контракту Kimi Code, поэтому тестируем их как
чёрный ящик: JSON на stdin, exit code и stderr/stdout наружу.
"""
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = str(Path(__file__).resolve().parents[3])
HOOKS_DIR = os.path.join(ROOT, ".kimi-code", "hooks")


def run_hook(script, payload, event="PreToolUse", cwd=ROOT):
    if payload is not None:
        payload = {"hook_event_name": event, "cwd": cwd, "tool_input": {"path": payload}}
    return subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, script)],
        input=json.dumps(payload) if payload is not None else "не json",
        check=False, capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=30,
    )


def install_hooks(config_dir):
    return subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, "install.py")],
        env={**os.environ, "KIMI_CODE_HOME": str(config_dir), "PATH": ""},
        check=False, capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=30,
    )


def test_install_migrates_only_current_project_and_adds_missing_hook(tmp_path):
    config = tmp_path / "config.toml"
    project = Path(ROOT).as_posix()
    foreign = (tmp_path / "other-project" / "tools" / "hooks" / "pre_write_guard.py").as_posix()
    original = (
        "# Сохраняем конфигурацию других проектов\n"
        "[[hooks]]\n"
        'event = "PreToolUse"\n'
        f'command = "python {foreign}"\n'
        "[[hooks]]\n"
        'event = "PreToolUse"\n'
        f'command = "python {project}/tools/hooks/pre_write_guard.py" # keep comment\n'
        "timeout = 20\n"
    )
    config.write_text(original, encoding="utf-8")
    result = install_hooks(tmp_path)
    assert result.returncode == 0, result.stderr
    content = config.read_text(encoding="utf-8")
    hooks = tomllib.loads(content)["hooks"]
    assert len(hooks) == 3
    assert hooks[0]["command"] == f"python {foreign}"
    assert hooks[1]["command"] == f"python {project}/.kimi-code/hooks/pre_write_guard.py"
    assert hooks[1]["timeout"] == 20
    assert f"{project}/.kimi-code/hooks/post_write_lint.py" in hooks[2]["command"]
    assert "# keep comment" in content
    backups = list(tmp_path.glob("config.toml.*.bak"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original
    assert install_hooks(tmp_path).returncode == 0
    assert config.read_text(encoding="utf-8") == content
    assert list(tmp_path.glob("config.toml.*.bak")) == backups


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
        path = Path(__file__).with_name("_tmp_lint_target.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write("import time\n\ntime.sleep(1)  # TODO убрать\n")
        yield path.resolve().relative_to(ROOT).as_posix()
        os.unlink(path)

    def test_reports_violations(self, bad_file):
        result = run_hook("post_write_lint.py", bad_file, event="PostToolUse")
        assert result.returncode == 0
        assert "[post-write-lint]" in result.stdout
        assert "sleep" in result.stdout
        assert "TODO" in result.stdout

    def test_silent_on_clean_file(self):
        result = run_hook("post_write_lint.py", ".kimi-code/harness/tools/check_line_length.py", event="PostToolUse")
        assert result.returncode == 0
        assert result.stdout == ""

    def test_runner_artifacts_do_not_trigger_lint(self, tmp_path):
        (tmp_path / "screenshot_store.py").touch()
        relative = ".kimi-code/data/runs/demo/scratch/probe.py"
        probe = tmp_path / relative
        probe.parent.mkdir(parents=True)
        probe.write_text("# TODO\n", encoding="utf-8")
        result = run_hook("post_write_lint.py", relative, event="PostToolUse", cwd=str(tmp_path))
        assert result.returncode == 0
        assert result.stdout == ""

    def test_ignores_foreign_project(self, tmp_path):
        result = run_hook("post_write_lint.py", "tests/x.py", event="PostToolUse",
                          cwd=str(tmp_path))
        assert result.returncode == 0
        assert result.stdout == ""
