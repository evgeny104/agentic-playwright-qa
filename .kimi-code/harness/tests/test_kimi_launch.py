import json
from io import StringIO
from pathlib import Path

from harness.tools import launch_kimi


def test_tool_trace_pairs_calls_without_storing_input_or_output(capsys):
    lines = [
        '{"role":"assistant","tool_calls":[{"id":"test","function":{"name":"Bash","arguments":"private"}}]}\n',
        '{"role":"tool","tool_call_id":"unknown","content":"unmatched"}\n',
        '{"role":"tool","tool_call_id":"test","content":"private"}\n',
    ]
    stream = StringIO()
    launch_kimi.tool_events(lines, stream)
    assert capsys.readouterr().out == "".join(lines)
    assert "private" not in stream.getvalue()
    result = json.loads(stream.getvalue())
    assert result["name"] == "Bash"
    assert result["delivery_ms"] >= 0


def test_launcher_sets_timeout_and_keeps_interactive_cli(monkeypatch):
    def run(command, *, cwd, env):
        assert command == ["kimi", "--agent", "qa-orchestrator"]
        assert env["KIMI_SUBAGENT_TIMEOUT_MS"] == "600000"
        assert cwd == Path(__file__).resolve().parents[3]
        assert (cwd / ".kimi-code/agents/qa-orchestrator.md").is_file()
        return 0

    monkeypatch.delenv("KIMI_SUBAGENT_TIMEOUT_MS", raising=False)
    monkeypatch.setattr(launch_kimi.subprocess, "call", run)
    assert launch_kimi.main([]) == 0
