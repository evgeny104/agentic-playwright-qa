"""Тесты runner'а пайплайна .kimi-code/harness/tools/pipeline.py на синтетических ранах."""
import hashlib
import json
import sys
from argparse import Namespace
from pathlib import Path

import pytest
from harness.runner import cli as pipeline

FIXTURES = Path(__file__).with_name("fixtures")
RUN_ID = "20261201-120000-demo-tab-ab12"


def make_run(tmp_path):
    """Синтетический ран: run.json + каталоги фаз. Возвращает путь к рану."""
    run_dir = tmp_path / "runs" / RUN_ID
    for sub in pipeline.PHASE_DIRS:
        (run_dir / sub).mkdir(parents=True)
    meta = {"run_id": RUN_ID, "created_at": "2026-12-01T12:00:00", "task": "demo",
            "url": "https://example.com/", "workflow": "Create Tests",
            "target": {"ticker": "demo", "tab": "tab"}}
    (run_dir / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    return run_dir


def copy_fixture(run_dir, fixture, dest):
    with (FIXTURES / fixture).open(encoding="utf-8") as f:
        data = json.load(f)
    path = run_dir / dest
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def gate(tmp_path, name):
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID, gate_name=name)
    return pipeline.cmd_gate(args)


def test_init_creates_structure(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline.workflow, "git_paths", lambda root: [])
    args = Namespace(data_dir=str(tmp_path), url="https://example.com/", task="demo",
                     ticker="demo", tab="tab", workflow="Create Tests")
    assert pipeline.cmd_init(args) == 0
    runs = list((tmp_path / "runs").iterdir())
    assert len(runs) == 1
    run_dir = runs[0]
    assert pipeline.RUN_ID_RE.match(run_dir.name)
    for sub in pipeline.PHASE_DIRS:
        assert (run_dir / sub).is_dir()
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert meta["target"] == {"ticker": "demo", "tab": "tab"}


@pytest.mark.parametrize("exit_codes, expected", [([0], "done"), ([1, 1, 1], "failed")])
def test_create_tests_requires_approval_and_uses_pytest_exit_code(tmp_path, monkeypatch, exit_codes, expected):
    run_dir = make_run(tmp_path)
    state_file = run_dir / "state.json"
    workflow = pipeline.workflow
    workflow.write_json(state_file, workflow.initial_state([]))
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    checklist = copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    checklist["source_analysis"]["sha256"] = workflow.sha256(run_dir / "01-analysis/analysis.json")
    workflow.write_json(run_dir / workflow.CHECKLIST, checklist)

    def advance(stage, approve=None):
        args = Namespace(data_dir=str(tmp_path), run=RUN_ID, stage=stage, approve=approve, revise=False)
        if stage in pipeline.AGENTS and pipeline.cmd_agent_start(args) != 0:
            return 2
        return pipeline.cmd_advance(args)

    assert advance("automation") == 2
    assert advance("analysis") == 0
    assert advance("design") == 0
    assert advance("automation") == 2
    assert advance("approval", "old-hash") == 2
    assert advance("approval", workflow.checklist_hash(run_dir)) == 0
    assert (run_dir / "02-design" / "approved-checklist.json").is_file()
    assert pipeline.cmd_promote(Namespace(data_dir=str(tmp_path), run=RUN_ID)) == 2

    def checked_candidate(run_dir, state, root, validate_automation, validate_checklist, run_id):
        state["candidate_hashes"] = {}
        state["candidate_checklist_sha256"] = workflow.checklist_hash(run_dir)
        return []

    def pytest_process(command, *, stdout, **kwargs):
        assert command[1:4] == ["-m", "pytest", "-o"]
        assert "--allure-html" in command
        stdout.write("========== 1 passed in 1.00s ==========\n")
        return Namespace(returncode=next(codes))

    def save_diff(run_dir, *_):
        (run_dir / "git-diff.txt").write_text("diff\n", encoding="utf-8")

    codes = iter(exit_codes)
    monkeypatch.setattr(workflow, "check_candidate", checked_candidate)
    monkeypatch.setattr(workflow.subprocess, "run", pytest_process)
    monkeypatch.setattr(workflow, "save_diff", save_diff)
    for number, exit_code in enumerate(exit_codes, 1):
        assert advance("automation") == 0
        _, review = _review(number, "approve")
        workflow.write_json(run_dir / "04-review" / f"round-{number}.json", review)
        assert advance("review") == 0
        assert advance("pytest") == (1 if exit_code and number == 3 else 0)

    assert workflow.read_json(state_file)["stage"] == expected
    report = workflow.read_json(run_dir / "run-report.json")
    assert report["pytest"]["exit_code"] == exit_codes[-1]
    assert (run_dir / report["pytest"]["log"]).is_file()
    assert (run_dir / report["diff"]).is_file()
    assert (tmp_path / "checklists" / "demo" / "tab.json").exists() == (expected == "done")


def test_create_tests_limits_gate_retries(tmp_path):
    run_dir = make_run(tmp_path)
    workflow = pipeline.workflow
    state = workflow.initial_state([])
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID, stage="analysis", approve=None, revise=False)
    workflow.write_json(run_dir / "state.json", state)
    assert pipeline.cmd_agent_start(args) == 0
    assert pipeline.cmd_advance(args) == 0
    assert workflow.read_json(run_dir / "state.json")["attempt"] == 2
    assert pipeline.cmd_agent_start(args) == 0
    assert pipeline.cmd_advance(args) == 1
    assert workflow.read_json(run_dir / "state.json")["stage"] == "failed"


def test_agent_timeout_is_recorded_and_retried_without_running_gate(tmp_path, capsys):
    run_dir = make_run(tmp_path)
    workflow = pipeline.workflow
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    workflow.write_json(run_dir / "state.json", workflow.initial_state([]))
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID, stage="analysis", approve=None, revise=False,
                     agent_outcome="timeout", brief=True)
    assert pipeline.cmd_status(args) == 0
    assert json.loads(capsys.readouterr().out)["next_action"] == "call_agent"
    assert pipeline.cmd_advance(args) == 2
    capsys.readouterr()
    assert pipeline.cmd_agent_start(args) == 0
    assert pipeline.cmd_status(args) == 0
    assert json.loads(capsys.readouterr().out)["next_action"] == "complete_agent"
    assert pipeline.cmd_agent_start(args) == 2
    capsys.readouterr()
    assert pipeline.cmd_advance(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result["next_action"], result["agent"], result["attempt"]) == ("call_agent", "page-analyst", 2)
    state = workflow.read_json(run_dir / "state.json")
    assert (state["stage"], state["attempt"]) == ("analysis", 2)
    assert not (run_dir / "gates.jsonl").exists()
    assert not (run_dir / "01-analysis/analysis.json").exists()
    assert (run_dir / "01-analysis/scratch/incomplete-round-1-attempt-1-analysis.json").is_file()
    events = pipeline.timing.load(run_dir)
    assert {event["kind"]: event["outcome"] for event in events} == {"agent": "timeout", "stage": "timeout"}
    assert all(event["duration_ms"] >= 0 for event in events)


def test_analysis_timing_reports_gate_and_digest(tmp_path):
    run_dir = make_run(tmp_path)
    workflow = pipeline.workflow
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    workflow.write_json(run_dir / "state.json", workflow.initial_state([]))
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID, stage="analysis", approve=None, revise=False)
    assert pipeline.cmd_agent_start(args) == 0
    assert pipeline.cmd_advance(args) == 0
    state = workflow.read_json(run_dir / "state.json")
    assert state["analysis_sha256"] == workflow.sha256(run_dir / "01-analysis" / "analysis.json")
    events = {event["kind"]: event for event in pipeline.build_report(run_dir)["timings"]}
    assert set(events) == {"agent", "gate", "stage"}
    assert events["gate"]["name"] == "A"


def test_approved_scenarios_cannot_change_during_automation(tmp_path):
    run_dir = make_run(tmp_path)
    workflow = pipeline.workflow
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    checklist = copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    checklist["source_analysis"]["sha256"] = workflow.sha256(run_dir / "01-analysis/analysis.json")
    workflow.write_json(run_dir / workflow.CHECKLIST, checklist)
    state = workflow.initial_state([])
    state["approval_sha256"] = workflow.checklist_hash(run_dir)
    workflow.approve_design(run_dir, state)
    checklist["items"][0]["expected"] = "Изменённый ожидаемый результат"
    workflow.write_json(run_dir / workflow.CHECKLIST, checklist)
    problems = workflow.check_candidate(
        run_dir, state, pipeline.ROOT, pipeline.check_automation, pipeline.gate_b, RUN_ID,
    )
    assert problems == ["Сценарии изменены после утверждения. Восстановите утверждённые сценарии."]


@pytest.mark.parametrize("stage", ["analysis", "done"])
def test_diff_includes_new_files_and_excludes_initial_changes(tmp_path, stage):
    workflow = pipeline.workflow
    root = tmp_path / "repo"
    target = root / "tests" / "demo"
    target.mkdir(parents=True)
    data_dir = root / ".kimi-code" / "data"
    original = target / "test_old.py"
    original.write_text("before\n", encoding="utf-8")
    (root / ".gitignore").write_text("/.kimi-code/data/runs/\n", encoding="utf-8")
    assert workflow.git(root, "init", "-q").returncode == 0
    assert workflow.git(root, "add", ".").returncode == 0
    assert workflow.git(root, "-c", "user.name=QA", "-c", "user.email=qa@example.test",
                        "commit", "-qm", "Initial").returncode == 0
    original.write_text("user change\n", encoding="utf-8")
    state = workflow.initial_state(workflow.git_paths(root))
    state["stage"] = stage
    run_dir = make_run(data_dir)
    checklist = data_dir / "checklists" / "demo" / "tab.json"
    checklist.parent.mkdir(parents=True)
    checklist.write_text("{}\n", encoding="utf-8")
    (target / "test_tab.py").write_text("new test\n", encoding="utf-8")
    workflow.save_diff(run_dir, root, state)
    result = (run_dir / "git-diff.txt").read_text(encoding="utf-8")
    assert "+new test" in result
    assert "test_old.py" not in result
    assert (".kimi-code/data/checklists/demo/tab.json" in result) == (stage == "done")


def test_status_reads_run_from_default_data_directory(tmp_path, monkeypatch, capsys):
    run_dir = make_run(tmp_path / ".kimi-code" / "data")
    pipeline.workflow.write_json(run_dir / "state.json", pipeline.workflow.initial_state([]))
    monkeypatch.setattr(pipeline, "ROOT", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["pipeline.py", "status", "--run", RUN_ID, "--brief"])
    assert pipeline.main() == 0
    assert json.loads(capsys.readouterr().out)["next_action"] == "call_agent"


def test_gate_a_pass(tmp_path):
    run_dir = make_run(tmp_path)
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    assert gate(tmp_path, "A") == 0
    events = (run_dir / "gates.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert json.loads(events[0])["result"] == "pass"


def test_gate_a_fail_without_analysis(tmp_path):
    run_dir = make_run(tmp_path)
    assert gate(tmp_path, "A") == 1
    events = (run_dir / "gates.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert json.loads(events[0])["result"] == "fail"


def test_gate_b_pass_with_matching_sha(tmp_path):
    run_dir = make_run(tmp_path)
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    checklist = copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    digest = hashlib.sha256(
        (run_dir / "01-analysis/analysis.json").read_bytes()).hexdigest()
    checklist["source_analysis"]["sha256"] = digest
    (run_dir / "02-design/checklist.json").write_text(json.dumps(checklist),
                                                      encoding="utf-8")
    assert gate(tmp_path, "B") == 0


def test_gate_b_fail_on_sha_mismatch(tmp_path):
    run_dir = make_run(tmp_path)
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    assert gate(tmp_path, "B") == 1


def test_check_artifact_requires_checklist_without_advancing(tmp_path):
    run_dir = make_run(tmp_path)
    state_path = run_dir / "state.json"
    pipeline.workflow.write_json(state_path, pipeline.workflow.initial_state([]))
    start_state = state_path.read_bytes()
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID, stage="design", round=None)
    assert pipeline.cmd_check_artifact(args) == 1

    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    checklist = copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    checklist["source_analysis"]["sha256"] = pipeline.sha256_of(run_dir / "01-analysis/analysis.json")
    (run_dir / "02-design/checklist.json").write_text(json.dumps(checklist), encoding="utf-8")
    assert pipeline.cmd_check_artifact(args) == 0
    assert state_path.read_bytes() == start_state
    assert not (run_dir / "gates.jsonl").exists()


@pytest.mark.parametrize(("scenario_ids", "expected"), [(["sc-01"], 0), (["sc-99"], 1), (["sc-01", "sc-01"], 1)])
def test_gate_b_checks_scenario_source(tmp_path, scenario_ids, expected):
    run_dir = make_run(tmp_path)
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    checklist = copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    checklist["source_analysis"]["sha256"] = pipeline.sha256_of(run_dir / "01-analysis/analysis.json")
    checklist["items"][0]["source_scenarios"] = {"run_id": RUN_ID, "ids": scenario_ids}
    (run_dir / "02-design/checklist.json").write_text(json.dumps(checklist), encoding="utf-8")
    assert gate(tmp_path, "B") == expected


def test_gate_b_preserves_scenario_source_when_extending(tmp_path):
    run_dir = make_run(tmp_path)
    copy_fixture(run_dir, "analysis_valid.json", "01-analysis/analysis.json")
    checklist = copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    meta_path = run_dir / "run.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta_path.write_text(json.dumps({**meta, "workflow": "Extend Coverage"}), encoding="utf-8")
    canonical = tmp_path / "checklists/demo/tab.json"
    canonical.parent.mkdir(parents=True)
    checklist["items"][0]["source_scenarios"] = {"run_id": "20261130-120000-demo-tab-ab12", "ids": ["sc-99"]}
    canonical.write_text(json.dumps(checklist), encoding="utf-8")
    checklist["source_analysis"]["sha256"] = pipeline.sha256_of(run_dir / "01-analysis/analysis.json")
    path = run_dir / "02-design/checklist.json"
    path.write_text(json.dumps(checklist), encoding="utf-8")
    assert gate(tmp_path, "B") == 0

    checklist["items"][0]["source_scenarios"]["ids"] = ["sc-01"]
    path.write_text(json.dumps(checklist), encoding="utf-8")
    assert gate(tmp_path, "B") == 1


@pytest.mark.parametrize(("summary", "expected"), [
    (None, "В automation-result.json отсутствует непустая сводка pytest."),
    ("   ", "В automation-result.json отсутствует непустая сводка pytest."),
    ("2 passed", "summary_line '2 passed' не найдена в pytest.log"),
    ("1 passed", None),
])
def test_legacy_gate_c_requires_pytest_summary_in_log(tmp_path, summary, expected):
    run_dir = make_run(tmp_path)
    phase = run_dir / "03-automation"
    result = {
        "schema": "automation-result", "run_id": RUN_ID, "status": "success",
        "files_created": [], "files_modified": [], "checklist_updates": [],
    }
    if summary is not None:
        result["pytest"] = {
            "command": "python -m pytest", "collected": 1, "passed": 1, "failed": 0, "skipped": 0,
            "summary_line": summary, "log": "logs/pytest.log",
        }
    pipeline.workflow.write_json(phase / "automation-result.json", result)
    (phase / "logs" / "pytest.log").write_text("=== 1 passed ===\n", encoding="utf-8")
    assert pipeline.gate_c(run_dir, RUN_ID) == ([expected] if expected else [])
    assert pipeline.check_automation(run_dir, RUN_ID, managed=True) == []


def _review(rounds, last_verdict):
    return rounds, {"schema": "review-result", "run_id": RUN_ID, "verdict": last_verdict,
                    "findings": [], "summary": "ok"}


def test_gate_d_approve(tmp_path):
    run_dir = make_run(tmp_path)
    _, review = _review(1, "approve")
    (run_dir / "04-review/round-1.json").write_text(json.dumps(review), encoding="utf-8")
    assert gate(tmp_path, "D") == 0


def test_gate_d_blocks_fourth_iteration(tmp_path):
    run_dir = make_run(tmp_path)
    _, review = _review(3, "request_changes")
    for number in range(1, 4):
        (run_dir / f"04-review/round-{number}.json").write_text(json.dumps(review),
                                                                encoding="utf-8")
    assert gate(tmp_path, "D") == 1


def test_promote(tmp_path):
    run_dir = make_run(tmp_path)
    copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID)
    assert pipeline.cmd_promote(args) == 0
    dest = tmp_path / "checklists" / "demo" / "tab.json"
    promoted = json.loads(dest.read_text(encoding="utf-8"))
    assert "promoted_at" in promoted


def test_create_tests_publication_preserves_existing_canonical_checklist(tmp_path):
    run_dir = make_run(tmp_path)
    copy_fixture(run_dir, "checklist_valid.json", "02-design/checklist.json")
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID)
    dest = tmp_path / "checklists" / "demo" / "tab.json"
    dest.parent.mkdir(parents=True)
    dest.write_text("existing checklist", encoding="utf-8")
    assert pipeline.promote_checklist(args, run_dir, new_only=True) == 2
    assert dest.read_text(encoding="utf-8") == "existing checklist"


def test_status_and_finish(tmp_path):
    make_run(tmp_path)
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID)
    assert pipeline.cmd_status(args) == 0
    assert pipeline.cmd_finish(args) == 0
    report = json.loads(
        (tmp_path / "runs" / RUN_ID / "run-report.json").read_text(encoding="utf-8"))
    assert report["run_id"] == RUN_ID


def test_rejects_bad_run_id(tmp_path):
    args = Namespace(data_dir=str(tmp_path), run="../../etc")
    with pytest.raises(SystemExit) as exc:
        pipeline.cmd_status(args)
    assert exc.value.code == 2
