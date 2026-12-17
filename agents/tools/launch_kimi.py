"""Запускает Kimi CLI с настраиваемым тайм-аутом субагентов."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import perf_counter

if __package__:
    from . import timing
else:
    import timing

DEFAULT_TIMEOUT_MS = 600_000
TIMEOUT_ENV = "KIMI_SUBAGENT_TIMEOUT_MS"


def tool_events(lines, stream):
    pending = {}
    for line in lines:
        sys.stdout.write(line)
        sys.stdout.flush()
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        for call in event.get("tool_calls") or []:
            if call.get("id") and call.get("function", {}).get("name"):
                pending[call["id"]] = (call["function"]["name"], timing.now(), perf_counter())
        item = pending.pop(event.get("tool_call_id"), None)
        if item and event.get("role") == "tool":
            name, started_at, started = item
            content = event.get("content")
            return_text = content if isinstance(content, str) else ""
            outcome = "timeout" if "\nstop_reason: timed_out" in return_text else "result"
            stream.write(json.dumps({"kind": "tool", "source": "kimi-stream", "name": name,
                                     "observed_at": started_at,
                                     "delivery_ms": round((perf_counter() - started) * 1000),
                                     "outcome": outcome}) + "\n")
            stream.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout-ms", type=int, default=os.environ.get(TIMEOUT_ENV) or DEFAULT_TIMEOUT_MS)
    parser.add_argument("--trace-file", type=Path, help="замеры видимых вызовов Kimi в режиме -p")
    args, kimi_args = parser.parse_known_args(argv)
    if args.timeout_ms <= 0:
        parser.error("--timeout-ms должен быть положительным")
    if kimi_args[:1] == ["--"]:
        kimi_args = kimi_args[1:]
    if args.trace_file and not any(arg in {"-p", "--prompt"} for arg in kimi_args):
        parser.error("--trace-file доступен в режиме -p")
    if args.trace_file and any(arg.startswith("--output-format") for arg in kimi_args):
        parser.error("--trace-file сам включает --output-format stream-json")
    is_resume = any(arg in {"-S", "--session", "-c", "--continue"} or arg.startswith("--session=")
                    for arg in kimi_args)
    root = Path(__file__).resolve().parents[2]
    env = {**os.environ, TIMEOUT_ENV: str(args.timeout_ms),
           "PATH": os.pathsep.join((str(Path(sys.executable).parent), os.environ.get("PATH", "")))}
    command = ["kimi", *([] if is_resume else ["--agent", "qa-orchestrator"]), *kimi_args]
    try:
        if not args.trace_file:
            return subprocess.call(command, cwd=root, env=env)
        args.trace_file.parent.mkdir(parents=True, exist_ok=True)
        with args.trace_file.open("a", encoding="utf-8") as trace, subprocess.Popen(
            [*command, "--output-format", "stream-json"], cwd=root, env=env,
            stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
        ) as process:
            tool_events(process.stdout, trace)
        return process.returncode
    except FileNotFoundError:
        print("Kimi CLI не найден в PATH.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
