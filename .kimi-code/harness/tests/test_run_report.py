"""Тесты агрегатора телеметрии .kimi-code/harness/tools/run_report.py на синтетическом ране."""
import json
import os

from harness.tools.run_report import brief_report, build_report

RUN_META = {
    "run_id": "20261201-120000-demo-tab-ab12",
    "created_at": "2026-12-01T12:00:00",
    "workflow": "Create Tests",
    "target": {"ticker": "demo", "tab": "tab"},
}


def write_json(run_dir, rel, data):
    path = os.path.join(run_dir, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def make_full_run(run_dir):
    write_json(run_dir, "run.json", RUN_META)
    write_json(run_dir, "01-analysis/analysis.json", {"run_id": RUN_META["run_id"]})
    write_json(run_dir, "01-analysis/analysis.md", {})
    write_json(run_dir, "01-analysis/dom_inventory.json", {})
    write_json(run_dir, "02-design/checklist.json", {"run_id": RUN_META["run_id"]})
    write_json(run_dir, "03-automation/automation-result.json", {"status": "success"})
    write_json(run_dir, "04-review/round-1.json", {
        "verdict": "request_changes",
        "findings": [{"severity": "major"}, {"severity": "nit"}],
    })
    write_json(run_dir, "04-review/round-2.json", {
        "verdict": "approve",
        "findings": [{"severity": "minor"}],
    })
    logs = os.path.join(run_dir, "03-automation", "logs")
    os.makedirs(logs, exist_ok=True)
    with open(os.path.join(logs, "pytest.log"), "w", encoding="utf-8") as f:
        f.write("test line\n============= 14 passed, 2 skipped in 61.20s =============\n")
    with open(os.path.join(run_dir, "gates.jsonl"), "w", encoding="utf-8") as f:
        f.write('{"gate": "A", "attempt": 1, "result": "fail"}\n')
        f.write('{"gate": "A", "attempt": 2, "result": "pass"}\n')
        f.write("битая строка\n")


def test_full_run(tmp_path):
    make_full_run(str(tmp_path))
    report = build_report(str(tmp_path))

    assert report["schema"] == "run-report"
    assert report["run_id"] == RUN_META["run_id"]
    assert all(p["status"] == "done" for p in report["phases"].values())

    assert report["pytest"]["passed"] == 14
    assert report["pytest"]["skipped"] == 2
    assert report["pytest"]["failed"] == 0

    assert report["gates"]["events"] == 2
    assert report["gates"]["failures"] == 1
    assert report["gates"]["by_gate"]["A"] == {"attempts": 2, "failures": 1}

    review = report["review"]
    assert review["rounds"] == 2
    assert review["final_verdict"] == "approve"
    assert review["open_findings"] == {"blocker": 0, "major": 0, "minor": 1, "nit": 0}

    assert report["duration_s"] is not None


def test_empty_run(tmp_path):
    write_json(str(tmp_path), "run.json", RUN_META)
    report = build_report(str(tmp_path))

    assert all(p["status"] == "missing" for p in report["phases"].values())
    assert report["pytest"] is None
    assert report["gates"] == {"events": 0, "failures": 0, "by_gate": {}}
    assert report["review"]["final_verdict"] is None
    assert report["duration_s"] is None


def test_brief_report_only_links_html_from_run_log(tmp_path):
    run_dir = tmp_path / "data" / "runs" / RUN_META["run_id"]
    make_full_run(run_dir)
    html = tmp_path / "reports" / "2026-12-01_12-00-15" / "allure-report" / "index.html"
    html.parent.mkdir(parents=True)
    log = run_dir / "03-automation/logs/pytest.log"
    with log.open("a", encoding="utf-8") as stream:
        stream.write(f"Allure-отчёт: {html}\n")
    report = build_report(run_dir)
    assert brief_report(report, run_dir, tmp_path, [])["pytest"]["allure_html"] is None

    report["pytest"]["allure"] = "03-automation/allure-results/round-2"
    archive = run_dir / "03-automation/allure-report/round-2"
    archive.mkdir(parents=True)
    (archive / "index.html").touch()
    archived = brief_report(report, run_dir, tmp_path, [])["pytest"]["allure_html"]
    assert archived == archive.relative_to(tmp_path).as_posix()

    html.touch()
    result = brief_report(report, run_dir, tmp_path, ["pages/demo/tab_page.py"])
    assert result["pytest"]["allure_html"] == "reports/2026-12-01_12-00-15/allure-report"
    assert result["pytest"]["summary"] == "14 passed, 2 skipped in 61.20s"
    assert result["review"]["final_verdict"] == "approve"
    assert "phases" not in result and "timings" not in result
