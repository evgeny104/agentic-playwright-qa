"""Тесты runner'а пайплайна tools/pipeline.py на синтетических ранах."""
import hashlib
import json
import os
from argparse import Namespace

import pytest

from tools import pipeline

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIXTURES = os.path.join(ROOT, "tests", "harness", "fixtures")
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
    with open(os.path.join(FIXTURES, fixture), encoding="utf-8") as f:
        data = json.load(f)
    path = run_dir / dest
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def gate(tmp_path, name):
    args = Namespace(data_dir=str(tmp_path), run=RUN_ID, gate_name=name)
    return pipeline.cmd_gate(args)


def test_init_creates_structure(tmp_path):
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
