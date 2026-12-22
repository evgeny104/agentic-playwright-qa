"""Runner пайплайна QA-агентов: механика ранов и quality gates в коде.

Зачем: оркестратор (LLM) держит в голове только делегирование и суждения;
run-id, структура каталогов, проверки gates, журнал gates.jsonl, лимит
итераций ревью и promote checklist выполняет этот детерминированный скрипт.

Использование:
    python .kimi-code/harness/tools/pipeline.py init --url U --task T --ticker tsla --tab overview \
        --workflow "Create Tests"
    python .kimi-code/harness/tools/pipeline.py gate A|B|C|D --run <run-id>
    python .kimi-code/harness/tools/pipeline.py status --run <run-id>
    python .kimi-code/harness/tools/pipeline.py promote --run <run-id>
    python .kimi-code/harness/tools/pipeline.py finish --run <run-id>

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
from pathlib import Path

from harness.runner import workflow
from harness.tools import timing, validate_artifact
from harness.tools.run_report import brief_report, build_report, print_summary

ROOT = str(Path(__file__).resolve().parents[3])
TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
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
    if not RUN_ID_RE.fullmatch(args.run):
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
    schema = read_json(TOOLS_DIR / "schemas" / schema_name)
    artifact = read_json(path)
    if artifact is None:
        return [f"{label}: не читается как JSON"]
    return validate_artifact.validate(artifact, schema)


def sha256_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_tool(cmd, cwd=ROOT):
    name = cmd[2] if cmd[1] == "-m" else Path(cmd[1]).stem
    with timing.measure("tool", name) as measurement:
        try:
            result = subprocess.run(cmd, check=False, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", cwd=cwd, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            measurement["outcome"] = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else "error"
            return 2, str(exc)
        measurement.update(exit_code=result.returncode, outcome="failed" if result.returncode else "ok")
    return result.returncode, (result.stdout + result.stderr).strip()


# --- команды -----------------------------------------------------------------


def cmd_init(args):
    if not all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", part) for part in (args.ticker, args.tab)):
        print("Тикер и вкладка должны состоять из строчных букв ASCII, цифр и дефисов.")
        return 2
    canonical = Path(args.data_dir) / "checklists" / args.ticker / f"{args.tab}.json"
    if args.workflow == "Create Tests" and canonical.exists():
        print("Для этой вкладки уже есть канонический checklist. Выберите Extend Coverage.")
        return 2
    initial_changes = workflow.git_paths(ROOT) if args.workflow == "Create Tests" else None
    if initial_changes is not None and not isinstance(initial_changes, list):
        print(initial_changes)
        return 2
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
    if initial_changes is not None:
        workflow.write_json(Path(run_dir) / "state.json", workflow.initial_state(initial_changes))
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


def check_scenario_sources(run_dir, checklist, analysis, run_id):
    """Сверить новые ссылки с анализом, сохранив происхождение старых пунктов."""
    items = [item for item in checklist["items"] if "source_scenarios" in item]
    if not items:
        return []
    errors = validate_file("analysis.schema.json", analysis, "analysis.json")
    if errors:
        return errors
    data = read_json(analysis)
    if data["run_id"] != run_id:
        return ["analysis.json: источники сценариев относятся к другому запуску"]
    scenario_ids = [scenario["id"] for scenario in data["scenarios"]]
    inherited = {}
    meta = read_json(Path(run_dir) / "run.json") or {}
    if meta.get("workflow") == "Extend Coverage":
        target = checklist["target"]
        path = Path(run_dir).parent.parent / "checklists" / target["ticker"] / f"{target['tab']}.json"
        canonical = read_json(path) or {}
        inherited = {item["id"]: item.get("source_scenarios") for item in canonical.get("items", [])}

    problems = []
    for item in items:
        source = item["source_scenarios"]
        if source == inherited.get(item["id"]):
            continue
        if source["run_id"] != run_id:
            problems.append(f"{item['id']}: ссылка на сценарии другого запуска")
            continue
        if len(set(source["ids"])) != len(source["ids"]):
            problems.append(f"{item['id']}: повторяющиеся ссылки на сценарии анализа")
        for scenario_id in source["ids"]:
            if scenario_ids.count(scenario_id) != 1:
                problems.append(f"{item['id']}: сценарий {scenario_id} отсутствует или неоднозначен в analysis.json")
    return problems


def gate_b(run_dir, run_id):
    problems = []
    checklist = os.path.join(run_dir, "02-design", "checklist.json")
    analysis = os.path.join(run_dir, "01-analysis", "analysis.json")
    if not os.path.isfile(checklist):
        return ["нет 02-design/checklist.json"]
    errors = validate_file("checklist.schema.json", checklist, "checklist.json")
    if errors:
        return errors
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
    return problems or check_scenario_sources(run_dir, data, analysis, run_id)


def check_automation(run_dir, run_id, *, managed=False):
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

    if problems:
        return problems
    if not managed:
        log_path = os.path.join(run_dir, "03-automation", "logs", "pytest.log")
        summary = (data.get("pytest") or {}).get("summary_line", "").strip()
        if not summary:
            problems.append("В automation-result.json отсутствует непустая сводка pytest.")
        if not os.path.isfile(log_path):
            problems.append("нет 03-automation/logs/pytest.log")
        elif summary:
            with open(log_path, encoding="utf-8", errors="replace") as f:
                log_text = f.read()
            if summary not in log_text:
                problems.append(f"summary_line {summary!r} не найдена в pytest.log")

    changed = [p for p in data.get("files_created", []) + data.get("files_modified", [])
               if p.endswith(".py")]
    if changed:
        code, out = run_tool([sys.executable, "-m", "ruff",
                              "check", *changed, "--output-format=concise"])
        if code != 0:
            problems.append(f"ruff: {out.splitlines()[0] if out else 'ошибка'}")
        code, out = run_tool([sys.executable,
                              str(TOOLS_DIR / "check_line_length.py"), *changed])
        if code != 0:
            problems.append("check_line_length: есть строки длиннее 121")

    checklist = os.path.join(run_dir, "02-design", "checklist.json")
    if os.path.isfile(checklist):
        code, out = run_tool([sys.executable,
                              str(TOOLS_DIR / "check_traceability.py"),
                              "--checklist", checklist])
        if code != 0:
            problems.append(f"traceability: {out.splitlines()[-1] if out else 'ошибка'}")
    return problems


def gate_c(run_dir, run_id):
    return check_automation(run_dir, run_id)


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
    if workflow.state_path(run_dir).is_file():
        print("Для этого запуска проверки выполняет команда advance.")
        return 2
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
    state = read_json(workflow.state_path(run_dir))
    if getattr(args, "brief", False):
        if state is None:
            print(json.dumps({"run_id": args.run, "managed": False}))
        else:
            report = read_json(Path(run_dir) / "run-report.json") if state["stage"] in workflow.TERMINAL_STAGES else None
            if report:
                print(json.dumps(brief_report(report, run_dir, ROOT, state.get("files", [])), ensure_ascii=False))
            else:
                show_brief_state(args.run, state)
        return 0
    if state:
        workflow.show_state(state)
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
    if workflow.state_path(run_dir).is_file():
        print("Для этого запуска публикация выполняется после успешного pytest через advance.")
        return 2
    return promote_checklist(args, run_dir)


def promote_checklist(args, run_dir, *, new_only=False, quiet=False):
    meta = read_json(os.path.join(run_dir, "run.json")) or {}
    target = meta.get("target") or {}
    checklist_path = os.path.join(run_dir, "02-design", "checklist.json")
    checklist = read_json(checklist_path)
    if checklist is None:
        if not quiet:
            print("Нечего promote: нет валидного 02-design/checklist.json")
        return 2
    checklist["promoted_at"] = now_iso()
    dest_dir = os.path.join(args.data_dir, "checklists",
                            target.get("ticker", "unknown"))
    dest = os.path.join(dest_dir, f"{target.get('tab', 'unknown')}.json")
    try:
        os.makedirs(dest_dir, exist_ok=True)
        with open(dest, "x" if new_only else "w", encoding="utf-8", newline="\n") as f:
            json.dump(checklist, f, ensure_ascii=False, indent=2)
            f.write("\n")
    except OSError as exc:
        if not quiet:
            print(f"Не удалось опубликовать checklist: {exc}")
        return 2
    if not quiet:
        print(f"Checklist promote'нут: {dest}")
    return 0


def cmd_finish(args):
    run_dir = run_dir_of(args)
    state = read_json(workflow.state_path(run_dir))
    if state:
        if state["stage"] not in workflow.TERMINAL_STAGES:
            print("Запуск ещё активен. Проверьте текущий этап через status.")
            return 2
        workflow.save_diff(Path(run_dir), ROOT, state)
    report = build_report(run_dir)
    out_path = os.path.join(run_dir, "run-report.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if getattr(args, "brief", False):
        files = state.get("files", []) if state else []
        print(json.dumps(brief_report(report, run_dir, ROOT, files), ensure_ascii=False))
    else:
        print_summary(report)
        print(f"  записан: {out_path}")
    return 0


AGENTS = {"analysis": "page-analyst", "design": "test-designer",
          "automation": "test-automator", "review": "test-reviewer"}


def show_brief_state(run_id, state):
    stage = state["stage"]
    agent = AGENTS.get(stage)
    if agent:
        action = "complete_agent" if state.get("agent_started_at") else "call_agent"
        if action == "complete_agent" and agent_outcome(state, "ok") == "timeout":
            action = "report_timeout"
    else:
        action = {"approval": "wait_for_approval", "pytest": "run_pytest"}.get(stage, "report")
    keys = ("attempt", "review_round", "approval_sha256", "analysis_sha256", "files")
    result = {key: state[key] for key in keys if key in state}
    print(json.dumps({
        "run_id": run_id, "stage": stage, "next_action": action, "agent": agent,
        "checkpoint": "state.json", "pytest_log": (state.get("pytest") or {}).get("log"),
        "problems": [problem[:240] for problem in state["problems"][:3]],
        **result,
    }, ensure_ascii=False))


def cmd_agent_start(args):
    run_dir = Path(run_dir_of(args))
    state = read_json(workflow.state_path(run_dir))
    if not state or state["stage"] != args.stage:
        print("Этап не совпадает с текущим. Проверьте status.")
        return 2
    if state.get("agent_started_at"):
        print("Попытка уже начата. Завершите её через advance до нового вызова агента.")
        return 2
    state["agent_started_at"] = timing.now()
    workflow.write_json(workflow.state_path(run_dir), state)
    return 0


def record_agent(run_dir, state, stage, outcome):
    started = state.pop("agent_started_at", None)
    if started:
        timing.record(run_dir, kind="agent", source="kimi", name=AGENTS[stage], stage=stage,
                      attempt=state["attempt"], review_round=state["review_round"], started_at=started,
                      duration_ms=timing.elapsed_ms(started, timing.now()), outcome=outcome)


def agent_outcome(state, reported):
    """Учесть лимит launcher, если CLI предложил продолжить просроченный вызов."""
    started = state.get("agent_started_at")
    limit = os.environ.get("KIMI_SUBAGENT_TIMEOUT_MS", "")
    if (reported == "ok" and started and limit.isdecimal() and int(limit) > 0
            and timing.elapsed_ms(started, timing.now()) > int(limit) + 10_000):
        return "timeout"
    return reported


def archive_incomplete(run_dir, stage, attempt, review_round):
    relative = {
        "analysis": "01-analysis/analysis.json",
        "design": "02-design/checklist.json",
        "automation": workflow.AUTOMATION,
        "review": f"04-review/round-{review_round}.json",
    }[stage]
    path = run_dir / relative
    if path.is_file():
        scratch = path.parent / "scratch"
        scratch.mkdir(exist_ok=True)
        destination = scratch / f"incomplete-round-{review_round}-attempt-{attempt}-{path.name}"
        path.replace(destination)


def cmd_advance(args):
    run_dir = Path(run_dir_of(args))
    state = read_json(workflow.state_path(run_dir))
    if not state or state["stage"] != args.stage:
        print("Этап не совпадает с текущим. Проверьте status.")
        return 2
    stage_started = state.get("stage_entered_at", timing.now())
    attempt = state["attempt"]
    review_round = state["review_round"]
    outcome = agent_outcome(state, getattr(args, "agent_outcome", "ok"))
    brief = getattr(args, "brief", False)
    if args.stage in AGENTS and not state.get("agent_started_at"):
        print("Зарегистрируйте попытку через agent-start до передачи результата субагента.")
        return 2
    if outcome != "ok" and args.stage not in AGENTS:
        print("Результат ошибки допустим после agent-start для текущего субагента.")
        return 2
    if args.stage == "approval":
        if args.revise:
            workflow.revise_design(run_dir, state)
        else:
            problems = gate_b(run_dir, args.run)
            if problems or args.approve != state["approval_sha256"] or workflow.checklist_hash(run_dir) != args.approve:
                print("Утверждение должно ссылаться на показанную версию checklist. " + "; ".join(problems))
                return 2
            workflow.approve_design(run_dir, state)
    elif args.approve or args.revise:
        print("Флаги подтверждения допустимы только на этапе approval.")
        return 2
    else:
        if args.stage in AGENTS:
            record_agent(run_dir, state, args.stage, outcome)
        with timing.collect(run_dir, args.stage, attempt, review_round):
            if outcome == "ok":
                workflow.advance(run_dir, state, args.run, ROOT, GATES, check_automation, log_gate, validate_file)
            else:
                archive_incomplete(run_dir, args.stage, attempt, review_round)
                workflow.retry_gate(state, [f"{AGENTS[args.stage]}: {outcome}. Артефакты этой попытки не проверены."])
    if state["stage"] == "done" and promote_checklist(args, run_dir, new_only=True, quiet=brief):
        workflow.transition(state, "failed", ["Канонический checklist не опубликован."])
    finished = timing.now()
    timing.record(run_dir, kind="stage", source="runner", name=args.stage, stage=args.stage,
                  attempt=attempt, review_round=review_round, started_at=stage_started,
                  duration_ms=timing.elapsed_ms(stage_started, finished), next_stage=state["stage"],
                  outcome=outcome if outcome != "ok" else ("failed" if state["problems"] else "ok"))
    state["stage_entered_at"] = finished
    workflow.write_json(workflow.state_path(run_dir), state)
    if not brief:
        workflow.show_state(state)
    if state["stage"] == "done":
        return cmd_finish(args)
    if state["stage"] == "failed":
        cmd_finish(args)
        return 1
    if brief:
        show_brief_state(args.run, state)
    return 0


def cmd_check_artifact(args):
    run_dir = Path(run_dir_of(args))
    if args.stage == "analysis":
        problems = gate_a(run_dir, args.run)
    elif args.stage == "design":
        problems = gate_b(run_dir, args.run)
    else:
        if args.stage == "automation":
            path = run_dir / workflow.AUTOMATION
            schema = "automation-result.schema.json"
        else:
            state = read_json(workflow.state_path(run_dir)) or {}
            review_round = args.round or state.get("review_round", 1)
            path = run_dir / "04-review" / f"round-{review_round}.json"
            schema = "review-result.schema.json"
        problems = validate_file(schema, path, path.name)
        if not problems and read_json(path)["run_id"] != args.run:
            problems.append(f"{path.name}: run_id не совпадает с текущим запуском")
    if problems:
        print("\n".join(problems))
        return 1
    print(f"Артефакт этапа {args.stage} прошёл предварительную проверку.")
    return 0


def main():
    force_utf8()
    parser = argparse.ArgumentParser(description="Runner пайплайна QA-агентов")
    parser.add_argument("--data-dir", default=os.path.join(ROOT, ".kimi-code", "data"),
                        help="каталог артефактов и чек-листов (по умолчанию .kimi-code/data/)")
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

    p_advance = sub.add_parser("advance", help="проверить результат текущего этапа и перейти к следующему")
    p_advance.add_argument("--run", required=True)
    p_advance.add_argument("--stage", choices=workflow.ACTIVE_STAGES, required=True)
    p_advance.add_argument("--agent-outcome", choices=("ok", "timeout", "error"), default="ok")
    p_advance.add_argument("--brief", action="store_true", help="показать только краткий JSON")
    approval = p_advance.add_mutually_exclusive_group()
    approval.add_argument("--approve", metavar="SHA256")
    approval.add_argument("--revise", action="store_true")
    p_advance.set_defaults(func=cmd_advance)

    p_agent_start = sub.add_parser("agent-start", help="зафиксировать начало вызова субагента")
    p_agent_start.add_argument("--run", required=True)
    p_agent_start.add_argument("--stage", choices=AGENTS, required=True)
    p_agent_start.set_defaults(func=cmd_agent_start)

    p_check = sub.add_parser("check-artifact", help="проверить артефакт без перехода и записи в журнал")
    p_check.add_argument("--run", required=True)
    p_check.add_argument("--stage", choices=AGENTS, required=True)
    p_check.add_argument("--round", type=int, help="раунд ревью, если он ещё не записан в состоянии")
    p_check.set_defaults(func=cmd_check_artifact)

    for name, func, help_text in [
            ("status", cmd_status, "состояние рана: gates, раунды ревью"),
            ("promote", cmd_promote, "скопировать checklist в канонические"),
            ("finish", cmd_finish, "сгенерировать run-report.json")]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--run", required=True)
        if name in {"status", "finish"}:
            p.add_argument("--brief", action="store_true", help="показать только краткий JSON")
        p.set_defaults(func=func)

    args = parser.parse_args()
    return args.func(args)
