"""Порядок этапов Create Tests и получение фактических результатов pytest."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from harness.tools import timing

TERMINAL_STAGES = {"done", "failed"}
ACTIVE_STAGES = ("analysis", "design", "approval", "automation", "review", "pytest")
MAX_REVIEW_ROUNDS = 3
MAX_GATE_ATTEMPTS = 2
CHECKLIST = "02-design/checklist.json"
AUTOMATION = "03-automation/automation-result.json"


def state_path(run_dir):
    return Path(run_dir) / "state.json"


def write_json(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def initial_state(existing_changes):
    return {
        "stage": "analysis",
        "stage_entered_at": timing.now(),
        "attempt": 1,
        "review_round": 1,
        "existing_changes": existing_changes,
        "problems": [],
    }


def show_state(state):
    public = {key: value for key, value in state.items() if key not in {"existing_changes", "candidate_hashes"}}
    print(json.dumps(public, ensure_ascii=False))


def git(root, *args):
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], cwd=root,
        encoding="utf-8", errors="replace", capture_output=True, check=False,
    )


def git_paths(root):
    try:
        tracked = git(root, "diff", "--name-only", "--no-renames", "-z", "HEAD")
        untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z")
    except OSError as exc:
        return f"Git недоступен: {exc}"
    if tracked.returncode or untracked.returncode:
        return tracked.stderr.strip() or untracked.stderr.strip() or "Не удалось получить состояние Git."
    return sorted(set((tracked.stdout + untracked.stdout).split("\0")) - {""})


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checklist_hash(run_dir):
    return sha256(run_dir / CHECKLIST)


def approve_design(run_dir, state):
    shutil.copyfile(run_dir / CHECKLIST, run_dir / "02-design" / "approved-checklist.json")
    transition(state, "automation")


def revise_design(run_dir, state):
    scratch = run_dir / "02-design" / "scratch"
    scratch.mkdir(exist_ok=True)
    if (run_dir / CHECKLIST).is_file():
        (run_dir / CHECKLIST).replace(scratch / f"checklist-{state['approval_sha256']}.json")
    transition(state, "design")


def scenario_fields(doc):
    return {
        **doc,
        "items": [{key: value for key, value in item.items() if key != "automation"} for item in doc["items"]],
    }


def transition(state, stage, problems=()):
    state.update(stage=stage, attempt=1, problems=list(problems))


def retry_gate(state, problems):
    if state["attempt"] >= MAX_GATE_ATTEMPTS:
        transition(state, "failed", problems)
    else:
        state["attempt"] += 1
        state["problems"] = problems


def retry_automation(state, problems):
    if state["review_round"] >= MAX_REVIEW_ROUNDS:
        transition(state, "failed", problems)
    else:
        state["review_round"] += 1
        transition(state, "automation", problems)


def candidate_files(root, state, meta, result):
    """Проверить список файлов до запуска линта и исключить исходные изменения пользователя."""
    declared = set(result["files_created"] + result["files_modified"])
    changed = git_paths(root)
    if isinstance(changed, str):
        return [], [changed]
    target = meta["target"]["ticker"]
    target_paths = (f"pages/{target}/", f"tests/{target}/")
    scoped = {path for path in changed if path.startswith(target_paths)}
    problems = []
    overlap = declared.intersection(state["existing_changes"])
    if overlap:
        problems.append(f"В список изменений включены файлы из исходного diff: {', '.join(sorted(overlap))}")
    missing = (scoped - set(state["existing_changes"])) - declared
    if missing:
        problems.append(f"В отчёте автоматизатора отсутствуют изменённые файлы: {', '.join(sorted(missing))}")
    if not declared or declared.difference(changed):
        problems.append("В отчёте нужен непустой список файлов из текущего Git diff.")
    for path in declared:
        resolved = (Path(root) / path).resolve()
        if (not path.startswith(("pages/", "tests/")) or ".." in Path(path).parts
                or not resolved.is_relative_to(Path(root).resolve()) or not resolved.is_file()):
            problems.append(f"Недопустимый путь автоматизации: {path}")
    return sorted(declared), problems


def check_candidate(run_dir, state, root, validate_automation, validate_checklist, run_id):
    try:
        approved = run_dir / "02-design" / "approved-checklist.json"
        if sha256(approved) != state["approval_sha256"]:
            return ["Сохранённая версия утверждённого checklist изменилась."]
        problems = validate_checklist(run_dir, run_id)
        if problems:
            return problems
        checklist = read_json(run_dir / CHECKLIST)
        if scenario_fields(checklist) != scenario_fields(read_json(approved)):
            return ["Сценарии изменены после утверждения. Восстановите утверждённые сценарии."]
        meta = read_json(run_dir / "run.json")
        target = pytest_target(meta)
        automated = [item["automation"].get("test", "") for item in checklist["items"]
                     if item["automation"]["status"] == "automated"]
        if not automated or any(not node.startswith(f"{target}::") for node in automated):
            return [f"Checklist должен ссылаться на автотесты новой вкладки в {target}."]
        result = read_json(run_dir / AUTOMATION)
        files, problems = candidate_files(root, state, meta, result)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"Не удалось прочитать артефакты автоматизации: {exc}"]
    if problems:
        return problems
    problems = validate_automation(run_dir, run_id, managed=True)
    if not problems:
        state["candidate_hashes"] = {path: sha256(Path(root) / path) for path in files}
        state["files"] = files
        state["candidate_checklist_sha256"] = checklist_hash(run_dir)
    return problems


def candidate_unchanged(run_dir, root, state):
    try:
        return (state["candidate_checklist_sha256"] == checklist_hash(run_dir)
                and all(sha256(Path(root) / path) == digest
                        for path, digest in state["candidate_hashes"].items()))
    except OSError:
        return False


def review_result(run_dir, state, run_id, validate_review):
    artifact = run_dir / "04-review" / f"round-{state['review_round']}.json"
    problems = validate_review("review-result.schema.json", artifact, artifact.name)
    report = {} if problems else read_json(artifact)
    if report and report["run_id"] != run_id:
        problems.append("Вердикт относится к другому запуску.")
    return report, problems


def pytest_target(meta):
    target = meta["target"]
    tab = target["tab"].replace("-", "_")
    return f"tests/{target['ticker']}/test_{tab}.py"


def run_pytest(run_dir, root, state):
    test_path = pytest_target(read_json(run_dir / "run.json"))
    relative_log = f"03-automation/logs/pytest-round-{state['review_round']}.log"
    allure_dir = f"03-automation/allure-results/round-{state['review_round']}"
    command = [sys.executable, "-m", "pytest", "-o", "addopts=", test_path, "-v", "--allure-html",
               f"--alluredir={run_dir / allure_dir}"]
    with timing.measure("tool", "pytest") as measurement, (run_dir / relative_log).open("w", encoding="utf-8") as log:
        try:
            result = subprocess.run(
                command, cwd=root, stdout=log, stderr=subprocess.STDOUT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=False, timeout=900,
            )
            exit_code = result.returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            log.write(f"\nОшибка запуска pytest: {exc}\n")
            exit_code = None
            measurement["outcome"] = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else "error"
        else:
            measurement.update(exit_code=exit_code, outcome="ok" if exit_code == 0 else "failed")
    shutil.copyfile(run_dir / relative_log, run_dir / "03-automation" / "logs" / "pytest.log")
    state["pytest"] = {"exit_code": exit_code, "command": command, "log": relative_log, "allure": allure_dir}
    return exit_code == 0


def advance(run_dir, state, run_id, root, gates, validate_automation, log_gate, validate_review):
    stage = state["stage"]
    if stage in {"analysis", "design", "automation"}:
        gate, next_stage = {"analysis": ("A", "design"), "design": ("B", "approval"),
                            "automation": ("C", "review")}[stage]
        with timing.measure("gate", gate) as measurement:
            if stage == "automation":
                problems = check_candidate(run_dir, state, root, validate_automation, gates["B"], run_id)
            else:
                problems = gates[gate](run_dir, run_id)
            measurement["outcome"] = "failed" if problems else "ok"
        log_gate(run_dir, gate, "fail" if problems else "pass", "; ".join(problems))
        if problems:
            retry_gate(state, problems)
            return
        if stage == "analysis":
            state["analysis_sha256"] = sha256(run_dir / "01-analysis" / "analysis.json")
        if stage == "design":
            state["approval_sha256"] = checklist_hash(run_dir)
        transition(state, next_stage)
        return
    if not candidate_unchanged(run_dir, root, state):
        retry_automation(state, ["Кандидат изменился после Gate C. Нужна повторная проверка и ревью."])
        return
    if stage == "review":
        with timing.measure("gate", "D") as measurement:
            report, problems = review_result(run_dir, state, run_id, validate_review)
            measurement["outcome"] = "failed" if problems else "ok"
        log_gate(run_dir, "D", "fail" if problems else "pass", "; ".join(problems))
        if problems:
            retry_gate(state, problems)
        elif report["verdict"] == "approve":
            transition(state, "pytest")
        elif report["verdict"] == "reject":
            transition(state, "failed", ["Reviewer отклонил изменения. См. отчёт раунда."])
        else:
            retry_automation(state, [f"Замечания reviewer: 04-review/round-{state['review_round']}.json"])
        return
    if run_pytest(run_dir, root, state) and candidate_unchanged(run_dir, root, state):
        transition(state, "done")
    else:
        retry_automation(state, [f"Pytest или проверка кандидата завершились ошибкой. Лог: {state['pytest']['log']}"])


def save_diff(run_dir, root, state):
    changed = git_paths(root)
    if isinstance(changed, str):
        (run_dir / "git-diff.txt").write_text(changed + "\n", encoding="utf-8")
        return
    meta = read_json(run_dir / "run.json")
    ticker = meta["target"]["ticker"]
    allowed = set(state.get("files", []))
    try:
        result = read_json(run_dir / AUTOMATION)
        declared = result.get("files_created", []) + result.get("files_modified", [])
        allowed.update(path for path in declared if isinstance(path, str) and path.startswith(("pages/", "tests/")))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    paths = [path for path in changed if path not in state["existing_changes"]
             and (path in allowed or path.startswith((f"pages/{ticker}/", f"tests/{ticker}/")))]
    if state["stage"] == "done":
        checklist = run_dir.resolve().parents[1] / "checklists" / ticker / f"{meta['target']['tab']}.json"
        project = Path(root).resolve()
        if checklist.is_relative_to(project):
            paths.append(checklist.relative_to(project).as_posix())
    if not paths:
        (run_dir / "git-diff.txt").write_text("", encoding="utf-8")
        return
    tracked = git(root, "diff", "--no-ext-diff", "HEAD", "--", *paths)
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths)
    chunks = [tracked.stdout, tracked.stderr, untracked.stderr]
    for path in filter(None, untracked.stdout.split("\0")):
        diff = git(root, "diff", "--no-ext-diff", "--no-index", "--", "/dev/null", path)
        chunks.extend((diff.stdout, diff.stderr))
    (run_dir / "git-diff.txt").write_text("".join(chunks), encoding="utf-8")
