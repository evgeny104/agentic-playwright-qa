"""Агрегирует телеметрию рана агентского пайплайна в run-report.json.

Использование:
    python .kimi-code/harness/tools/run_report.py .kimi-code/data/runs/<run-id>/

Читает артефакты рана (run.json, фазы 01-04, gates.jsonl, pytest.log,
round-*.json) и пишет run-report.json в корень рана. Скрипт
детерминированный, поэтому схема валидации не нужна (в отличие от
артефактов, которые пишут LLM-агенты).

Коды выхода: 0 — отчёт записан; 2 — ошибка запуска (нет каталога и т.п.).
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

if __package__:
    from . import timing
else:
    import timing

PHASES = {
    "01-analysis": ["analysis.json", "analysis.md", "dom_inventory.json"],
    "02-design": ["checklist.json"],
    "03-automation": ["automation-result.json"],
    "04-review": [],  # заполнение проверяется по наличию round-*.json
}

SUMMARY_RE = re.compile(r"^=+\s*(.+?)\s*=+\s*$")
COUNT_RE = re.compile(r"(\d+)\s+(passed|failed|skipped|xfailed|xpassed|errors?)")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def iso_mtime(path):
    return datetime.fromtimestamp(os.path.getmtime(path)).isoformat(timespec="seconds")


def collect_phase(run_dir, name, expected):
    phase_dir = os.path.join(run_dir, name)
    if not os.path.isdir(phase_dir):
        return {"status": "missing", "artifacts": [], "finished_at": None}
    artifacts = sorted(
        os.path.relpath(os.path.join(root, fname), run_dir).replace("\\", "/")
        for root, dirs, files in os.walk(phase_dir)
        for fname in files
        if "scratch" not in root.replace("\\", "/").split("/")
    )
    present = {os.path.basename(a) for a in artifacts}
    complete = all(any(a.endswith(e) for a in artifacts) for e in expected) and (
        name != "04-review" or any(a.startswith("round-") for a in present)
    )
    status = "done" if complete else "partial"
    latest = max(
        (os.path.join(root, fname) for root, _, files in os.walk(phase_dir) for fname in files),
        key=os.path.getmtime,
        default=None,
    )
    return {
        "status": status,
        "artifacts": artifacts,
        "finished_at": iso_mtime(latest) if latest else None,
    }


def parse_gates(run_dir):
    by_gate = {}
    events = failures = 0
    path = os.path.join(run_dir, "gates.jsonl")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                events += 1
                gate = str(event.get("gate", "?"))
                stats = by_gate.setdefault(gate, {"attempts": 0, "failures": 0})
                stats["attempts"] += 1
                if event.get("result") == "fail":
                    stats["failures"] += 1
                    failures += 1
    return {"events": events, "failures": failures, "by_gate": by_gate}


def parse_pytest(run_dir):
    candidates = [
        os.path.join(run_dir, "03-automation", "logs", "pytest.log"),
        os.path.join(run_dir, "pytest.log"),  # плоский формат ранов до реорганизации
    ]
    for path in candidates:
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        for line in reversed(lines):
            match = SUMMARY_RE.match(line.strip())
            if not match or not COUNT_RE.search(match.group(1)):
                continue
            counts = {"passed": 0, "failed": 0, "skipped": 0}
            for number, word in COUNT_RE.findall(match.group(1)):
                key = "failed" if word.startswith(("failed", "error")) else word
                if key in counts:
                    counts[key] += int(number)
            return {"summary_line": match.group(1), **counts}
    return None


def parse_review(run_dir):
    phase_dir = os.path.join(run_dir, "04-review")
    rounds = []
    if os.path.isdir(phase_dir):
        rounds = sorted(f for f in os.listdir(phase_dir) if re.fullmatch(r"round-\d+\.json", f))
    verdict = None
    open_findings = {"blocker": 0, "major": 0, "minor": 0, "nit": 0}
    if rounds:
        last = read_json(os.path.join(phase_dir, rounds[-1]))
        if last:
            verdict = last.get("verdict")
            for finding in last.get("findings", []):
                severity = finding.get("severity")
                if severity in open_findings:
                    open_findings[severity] += 1
    return {"rounds": len(rounds), "final_verdict": verdict, "open_findings": open_findings}


def build_report(run_dir):
    run_meta = read_json(os.path.join(run_dir, "run.json")) or {}
    state = read_json(os.path.join(run_dir, "state.json")) or {}
    pytest_info = parse_pytest(run_dir)
    if state:
        pytest_info = {**(pytest_info or {}), **state["pytest"]} if state.get("pytest") else None
    phases = {name: collect_phase(run_dir, name, expected) for name, expected in PHASES.items()}
    timings = timing.load(Path(run_dir))

    duration_s = None
    created_at = run_meta.get("created_at")
    finished = [p["finished_at"] for p in phases.values() if p["finished_at"]]
    if created_at and finished:
        try:
            start = datetime.fromisoformat(created_at)
            end = max(datetime.fromisoformat(t) for t in finished)
            duration_s = (end - start).total_seconds()
        except ValueError:
            pass

    return {
        "schema": "run-report",
        "run_id": run_meta.get("run_id") or os.path.basename(os.path.abspath(run_dir)),
        "workflow": run_meta.get("workflow"),
        "target": run_meta.get("target"),
        "created_at": created_at,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "duration_s": duration_s,
        "phases": phases,
        "gates": parse_gates(run_dir),
        "pytest": pytest_info,
        "review": parse_review(run_dir),
        **({"timings": timings} if timings else {}),
        **({"stage": state["stage"], "problems": state["problems"], "diff": "git-diff.txt"} if state else {}),
    }


def print_summary(report):
    print(f"run-report: {report['run_id']} ({report.get('workflow') or 'workflow не указан'})")
    for name, phase in report["phases"].items():
        print(f"  {name}: {phase['status']} ({len(phase['artifacts'])} артефактов)")
    gates = report["gates"]
    print(f"  gates: {gates['events']} событий, {gates['failures']} провалов")
    pytest_info = report["pytest"] or {}
    print(f"  pytest: {pytest_info.get('summary_line', 'прогона нет')}")
    review = report["review"]
    print(f"  review: раундов {review['rounds']}, вердикт {review['final_verdict']}, "
          f"открытые находки {review['open_findings']}")
    if report["duration_s"] is not None:
        print(f"  длительность: {report['duration_s'] / 60:.1f} мин")
    for event in report.get("timings", []):
        if event["kind"] in {"stage", "agent", "gate", "tool"}:
            print(f"  {event['kind']} {event['name']}: {event['duration_ms'] / 1000:.3f} с ({event['outcome']})")


def brief_report(report, run_dir, project_root, files):
    """Минимальная сводка для оркестратора. Подробный отчёт остаётся в каталоге запуска."""
    run_dir = Path(run_dir)
    pytest_info = report["pytest"] or {}
    log_candidates = [pytest_info.get("log") or "03-automation/logs/pytest.log", "pytest.log"]
    log = next((name for name in log_candidates if (run_dir / name).is_file()), None)
    html = None
    if log is not None:
        reports = (Path(project_root) / "reports").resolve()
        for line in (run_dir / log).read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip().startswith("Allure-отчёт: "):
                continue
            index = Path(line.strip().removeprefix("Allure-отчёт: ")).resolve()
            if (index.name == "index.html" and index.parent.name == "allure-report"
                    and index.is_relative_to(reports) and index.is_file()):
                html = "reports/" + index.parent.relative_to(reports).as_posix()
    if html is None and pytest_info.get("allure"):
        results = run_dir / pytest_info["allure"]
        if results.parent.name == "allure-results":
            archive = (results.parent.with_name("allure-report") / results.name).resolve()
            project = Path(project_root).resolve()
            if (archive.is_relative_to(project) and archive.is_relative_to(run_dir.resolve())
                    and (archive / "index.html").is_file()):
                html = archive.relative_to(project).as_posix()
    return {
        "run_id": report["run_id"],
        "workflow": report["workflow"],
        "stage": report.get("stage"),
        "next_action": "report",
        "target": report["target"],
        "files": files,
        "problems": [problem[:240] for problem in report.get("problems", [])[:3]],
        "gates": report["gates"],
        "review": report["review"],
        "pytest": {
            "summary": pytest_info.get("summary_line"),
            "exit_code": pytest_info.get("exit_code"),
            "log": log,
            "allure_results": pytest_info.get("allure"),
            "allure_html": html,
        },
        "diff": report.get("diff"),
        "report": "run-report.json",
    }


def force_utf8():
    """Переводит stdout/stderr в UTF-8 (Windows-консоль по умолчанию — cp1251)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def main():
    parser = argparse.ArgumentParser(description="Агрегация телеметрии рана в run-report.json")
    parser.add_argument("run_dir", help="каталог рана .kimi-code/data/runs/<run-id>/")
    args = parser.parse_args()
    force_utf8()

    if not os.path.isdir(args.run_dir):
        print(f"Каталог рана не найден: {args.run_dir}")
        return 2

    report = build_report(args.run_dir)
    out_path = os.path.join(args.run_dir, "run-report.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print_summary(report)
    print(f"  записан: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
