"""Сравнение реального рана с эталонными ожиданиями (eval уровня 3).

Зачем: после изменений harness (промпты, скиллы, хуки) ручной прогон пайплайна
на «золотой задаче» сверяется с зафиксированными ожиданиями — так заметна
регрессия качества, которую юнит-тесты не видят.

Использование:
    python .kimi-code/harness/tools/eval_run.py .kimi-code/harness/evals/tsla-overview.json

Спека eval'а (JSON): run_id — какой ран проверяем; expect — пороги:
- phases_done: фазы, которые обязаны быть в статусе done;
- pytest: failed (точно), passed_min (минимум);
- review: final_verdict (точно), rounds_max;
- gates: failures_max.

Коды выхода: 0 — все ожидания выполнены; 1 — есть расхождения; 2 — ошибка запуска.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_report import build_report

ROOT = str(Path(__file__).resolve().parents[3])


def check_expectations(report, expect):
    """Список (ok, сообщение) по каждому ожиданию из спеки."""
    results = []
    for phase in expect.get("phases_done", []):
        status = report["phases"].get(phase, {}).get("status", "missing")
        results.append((status == "done", f"фаза {phase}: {status} (ожидалось done)"))

    pytest_expect = expect.get("pytest", {})
    if pytest_expect:
        actual = report.get("pytest")
        if actual is None:
            results.append((False, "pytest: прогона нет"))
        else:
            if "failed" in pytest_expect:
                ok = actual["failed"] == pytest_expect["failed"]
                message = (f"pytest failed: {actual['failed']} "
                           f"(ожидалось {pytest_expect['failed']})")
                results.append((ok, message))
            if "passed_min" in pytest_expect:
                ok = actual["passed"] >= pytest_expect["passed_min"]
                message = (f"pytest passed: {actual['passed']} "
                           f"(ожидалось >= {pytest_expect['passed_min']})")
                results.append((ok, message))

    review_expect = expect.get("review", {})
    if "final_verdict" in review_expect:
        actual = report["review"]["final_verdict"]
        results.append((actual == review_expect["final_verdict"],
                        f"review verdict: {actual} (ожидалось {review_expect['final_verdict']})"))
    if "rounds_max" in review_expect:
        rounds = report["review"]["rounds"]
        results.append((rounds <= review_expect["rounds_max"],
                        f"review rounds: {rounds} (ожидалось <= {review_expect['rounds_max']})"))

    gates_expect = expect.get("gates", {})
    if "failures_max" in gates_expect:
        failures = report["gates"]["failures"]
        results.append((failures <= gates_expect["failures_max"],
                        f"gate failures: {failures} (ожидалось <= {gates_expect['failures_max']})"))
    return results


def force_utf8():
    """Переводит stdout/stderr в UTF-8 (Windows-консоль по умолчанию — cp1251)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def main():
    parser = argparse.ArgumentParser(description="Сверка рана с эталонными ожиданиями eval'а")
    parser.add_argument("spec", help="путь к спеке eval'а (.kimi-code/harness/evals/<name>.json)")
    args = parser.parse_args()
    force_utf8()

    try:
        with open(args.spec, encoding="utf-8") as f:
            spec = json.load(f)
    except (OSError, ValueError) as exc:
        print(f"Ошибка чтения спеки {args.spec}: {exc}")
        return 2

    run_dir = os.path.join(ROOT, ".kimi-code", "data", "runs", spec["run_id"])
    if not os.path.isdir(run_dir):
        print(f"Каталог рана не найден: {run_dir}")
        return 2

    report = build_report(run_dir)
    results = check_expectations(report, spec.get("expect", {}))

    print(f"eval: {spec.get('name', args.spec)} — ран {spec['run_id']}")
    failed = 0
    for ok, message in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {message}")
        failed += 0 if ok else 1
    print(f"Итог: {len(results) - failed}/{len(results)} ожиданий выполнено")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
