"""Runner пайплайна QA-агентов: механика ранов и quality gates в коде.

Зачем: оркестратор (LLM) держит в голове только делегирование и суждения;
run-id, структура каталогов, проверки gates, журнал gates.jsonl, лимит
итераций ревью и promote checklist выполняет этот детерминированный скрипт.

Использование:
    python tools/pipeline.py init --url U --task T --ticker tsla --tab overview \
        --workflow "Create Tests"
    python tools/pipeline.py gate A|B|C|D --run <run-id>
    python tools/pipeline.py status --run <run-id>
    python tools/pipeline.py promote --run <run-id>
    python tools/pipeline.py finish --run <run-id>

Коды выхода: 0 — успех/gate пройден; 1 — gate провален; 2 — ошибка запуска.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_artifact
from run_report import build_report, print_summary

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN_ID_RE = re.compile(r"^\d{8}-\d{6}-[a-z0-9]+(-[a-z0-9]+)*-[0-9a-f]{4}$")
PHASE_DIRS = ["01-analysis/scratch", "02-design/scratch", "03-automation/logs", "04-review"]
MAX_REVIEW_ROUNDS = 3


def force_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def run_dir_of(args):
    if not RUN_ID_RE.match(args.run):
        print(f"Некорректный run-id: {args.run}")
        sys.exit(2)
    return os.path.join(args.data_dir, "runs", args.run)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def log_gate(run_dir, gate, result, detail=""):
    path = os.path.join(run_dir, "gates.jsonl")
    attempt = 1
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            attempt += sum(1 for line in f
                           if f'"{gate}"' in line and '"gate"' in line)
    event = {"gate": gate, "attempt": attempt, "result": result,
             "at": now_iso(), "detail": detail}
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def validate_file(schema_name, path, label):
    """Список ошибок схемы для файла (пустой — валиден)."""
    schema = read_json(os.path.join(ROOT, "tools", "schemas", schema_name))
    artifact = read_json(path)
    if artifact is None:
        return [f"{label}: не читается как JSON"]
    return validate_artifact.validate(artifact, schema)


def sha256_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_tool(cmd, cwd=ROOT):
    result = subprocess.run(cmd, check=False, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", cwd=cwd, timeout=120)
    return result.returncode, (result.stdout + result.stderr).strip()


# --- команды -----------------------------------------------------------------


def cmd_init(args):
    run_id = (datetime.now().strftime("%Y%m%d-%H%M%S")
              + f"-{args.ticker}-{args.tab}-{secrets.token_hex(2)}")
    run_dir = os.path.join(args.data_dir, "runs", run_id)
    if os.path.exists(run_dir):
        print(f"Каталог рана уже существует: {run_dir}")
        return 2
    for sub in PHASE_DIRS:
        os.makedirs(os.path.join(run_dir, sub))
    meta = {"run_id": run_id, "created_at": now_iso(), "task": args.task,
            "url": args.url, "workflow": args.workflow,
            "target": {"ticker": args.ticker, "tab": args.tab}}
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"run_id: {run_id}")
    print(f"каталог: {run_dir}")
    return 0


def gate_a(run_dir, run_id):
    problems = []
    analysis = os.path.join(run_dir, "01-analysis", "analysis.json")
    if not os.path.isfile(analysis):
        return ["нет 01-analysis/analysis.json"]
    errors = validate_file("analysis.schema.json", analysis, "analysis.json")
    problems.extend(errors)
    data = read_json(analysis) or {}
    if data.get("run_id") != run_id:
        problems.append(f"analysis.json: run_id {data.get('run_id')!r} != {run_id!r}")
    meta = read_json(os.path.join(run_dir, "run.json")) or {}
    if data.get("analyzed_at", "") < meta.get("created_at", ""):
        problems.append("analysis.json: analyzed_at раньше создания рана (stale artifact)")
    return problems


def gate_b(run_dir, run_id):
    problems = []
    checklist = os.path.join(run_dir, "02-design", "checklist.json")
    analysis = os.path.join(run_dir, "01-analysis", "analysis.json")
    if not os.path.isfile(checklist):
        return ["нет 02-design/checklist.json"]
    errors = validate_file("checklist.schema.json", checklist, "checklist.json")
    problems.extend(errors)
    data = read_json(checklist) or {}
    if data.get("run_id") != run_id:
        problems.append(f"checklist.json: run_id {data.get('run_id')!r} != {run_id!r}")
    if os.path.isfile(analysis):
        actual = sha256_of(analysis)
        expected = (data.get("source_analysis") or {}).get("sha256")
        if expected != actual:
            problems.append("checklist.json: source_analysis.sha256 не совпадает "
                            "с sha256 analysis.json текущего рана")
    else:
        problems.append("нет 01-analysis/analysis.json для сверки sha256")
    return problems


def gate_c(run_dir, run_id):
    problems = []
    result_path = os.path.join(run_dir, "03-automation", "automation-result.json")
    if not os.path.isfile(result_path):
        return ["нет 03-automation/automation-result.json"]
    errors = validate_file("automation-result.schema.json", result_path,
                           "automation-result.json")
    problems.extend(errors)
    data = read_json(result_path) or {}
    if data.get("run_id") != run_id:
        problems.append(f"automation-result.json: run_id {data.get('run_id')!r} != {run_id!r}")

    log_path = os.path.join(run_dir, "03-automation", "logs", "pytest.log")
    if not os.path.isfile(log_path):
        problems.append("нет 03-automation/logs/pytest.log")
    else:
        with open(log_path, encoding="utf-8", errors="replace") as f:
            log_text = f.read()
        summary = (data.get("pytest") or {}).get("summary_line", "")
        if summary and summary not in log_text:
            problems.append(f"summary_line {summary!r} не найдена в pytest.log")

    changed = [p for p in data.get("files_created", []) + data.get("files_modified", [])
               if p.endswith(".py")]
    if changed:
        ruff = os.path.join(ROOT, ".venv", "Scripts", "ruff.exe")
        code, out = run_tool([ruff if os.path.isfile(ruff) else "ruff",
                              "check", *changed, "--output-format=concise"])
        if code != 0:
            problems.append(f"ruff: {out.splitlines()[0] if out else 'ошибка'}")
        code, out = run_tool([sys.executable,
                              os.path.join(ROOT, "tools", "check_line_length.py"), *changed])
        if code != 0:
            problems.append("check_line_length: есть строки длиннее 121")

    checklist = os.path.join(run_dir, "02-design", "checklist.json")
    if os.path.isfile(checklist):
        code, out = run_tool([sys.executable,
                              os.path.join(ROOT, "tools", "check_traceability.py"),
                              "--checklist", checklist])
        if code != 0:
            problems.append(f"traceability: {out.splitlines()[-1] if out else 'ошибка'}")
    return problems


def gate_d(run_dir, run_id):
    problems = []
    review_dir = os.path.join(run_dir, "04-review")
    rounds = sorted(f for f in os.listdir(review_dir) if re.fullmatch(r"round-\d+\.json", f)
                    ) if os.path.isdir(review_dir) else []
    if not rounds:
        return ["нет 04-review/round-N.json"]
    last = os.path.join(review_dir, rounds[-1])
    errors = validate_file("review-result.schema.json", last, rounds[-1])
    problems.extend(errors)
    data = read_json(last) or {}
    if data.get("run_id") != run_id:
        problems.append(f"{rounds[-1]}: run_id {data.get('run_id')!r} != {run_id!r}")
    verdict = data.get("verdict")
    print(f"  вердикт ревью (раунд {len(rounds)}): {verdict}")
    if verdict == "request_changes" and len(rounds) >= MAX_REVIEW_ROUNDS:
        problems.append(f"исчерпан лимит {MAX_REVIEW_ROUNDS} итераций ревью — "
                        "стоп с отчётом по оставшимся находкам")
    return problems


GATES = {"A": gate_a, "B": gate_b, "C": gate_c, "D": gate_d}


def cmd_gate(args):
    run_dir = run_dir_of(args)
    gate = args.gate_name.upper()
    print(f"Gate {gate} для рана {args.run}:")
    problems = GATES[gate](run_dir, args.run)
    if problems:
        for problem in problems:
            print(f"  FAIL  {problem}")
        log_gate(run_dir, gate, "fail", "; ".join(problems))
        print(f"Gate {gate}: провален ({len(problems)} проблем)")
        return 1
    log_gate(run_dir, gate, "pass")
    print(f"Gate {gate}: пройден")
    return 0


def cmd_status(args):
    run_dir = run_dir_of(args)
    events = []
    path = os.path.join(run_dir, "gates.jsonl")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            events = [json.loads(line) for line in f if line.strip()]
    print(f"Статус рана {args.run}:")
    if not events:
        print("  gates.jsonl пуст — gates ещё не выполнялись")
    for event in events:
        print(f"  gate {event['gate']} попытка {event['attempt']}: {event['result']}"
              + (f" — {event['detail']}" if event.get("detail") else ""))
    review_dir = os.path.join(run_dir, "04-review")
    rounds = [f for f in os.listdir(review_dir) if re.fullmatch(r"round-\d+\.json", f)
              ] if os.path.isdir(review_dir) else []
    print(f"  раундов ревью: {len(rounds)} из {MAX_REVIEW_ROUNDS}")
    return 0


def cmd_promote(args):
    run_dir = run_dir_of(args)
    meta = read_json(os.path.join(run_dir, "run.json")) or {}
    target = meta.get("target") or {}
    checklist_path = os.path.join(run_dir, "02-design", "checklist.json")
    checklist = read_json(checklist_path)
    if checklist is None:
        print("Нечего promote: нет валидного 02-design/checklist.json")
        return 2
    checklist["promoted_at"] = now_iso()
    dest_dir = os.path.join(args.data_dir, "checklists",
                            target.get("ticker", "unknown"))
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, f"{target.get('tab', 'unknown')}.json")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        json.dump(checklist, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Checklist promote'нут: {dest}")
    return 0


def cmd_finish(args):
    run_dir = run_dir_of(args)
    report = build_report(run_dir)
    out_path = os.path.join(run_dir, "run-report.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print_summary(report)
    print(f"  записан: {out_path}")
    return 0


def main():
    force_utf8()
    parser = argparse.ArgumentParser(description="Runner пайплайна QA-агентов")
    parser.add_argument("--data-dir", default=os.path.join(ROOT, "data"),
                        help="каталог data/ проекта (по умолчанию autodetect)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="создать ран: run-id, каталоги, run.json")
    p_init.add_argument("--url", required=True)
    p_init.add_argument("--task", required=True)
    p_init.add_argument("--ticker", required=True)
    p_init.add_argument("--tab", required=True)
    p_init.add_argument("--workflow", required=True,
                        choices=["Create Tests", "Extend Coverage", "Review Existing",
                                 "Fix Failed Tests"])
    p_init.set_defaults(func=cmd_init)

    p_gate = sub.add_parser("gate", help="выполнить quality gate и записать gates.jsonl")
    p_gate.add_argument("gate_name", choices=["A", "B", "C", "D", "a", "b", "c", "d"])
    p_gate.add_argument("--run", required=True)
    p_gate.set_defaults(func=cmd_gate)

    for name, func, help_text in [
            ("status", cmd_status, "состояние рана: gates, раунды ревью"),
            ("promote", cmd_promote, "скопировать checklist в канонические"),
            ("finish", cmd_finish, "сгенерировать run-report.json")]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--run", required=True)
        p.set_defaults(func=func)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
