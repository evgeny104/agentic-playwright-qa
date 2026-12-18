"""Локальные измерения runner и инструментов."""
import json
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

TIMING_FILE = "timings.jsonl"
CURRENT = ContextVar("timing_context", default=None)


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def elapsed_ms(started, finished):
    return max(0, round((datetime.fromisoformat(finished) - datetime.fromisoformat(started)).total_seconds() * 1000))


def record(run_dir, **event):
    with (Path(run_dir) / TIMING_FILE).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")


@contextmanager
def collect(run_dir, stage, attempt, review_round, *, source="runner"):
    token = CURRENT.set((run_dir, stage, attempt, review_round, source))
    try:
        yield
    finally:
        CURRENT.reset(token)


@contextmanager
def measure(kind, name, *, timeout_errors=()):
    context = CURRENT.get()
    result = {}
    if context is None:
        yield result
        return
    run_dir, stage, attempt, review_round, source = context
    started_at = now()
    start = perf_counter()
    try:
        yield result
    except Exception as exc:
        result.setdefault("outcome", "timeout" if isinstance(exc, timeout_errors) else "error")
        raise
    finally:
        record(run_dir, kind=kind, source=source, name=name, stage=stage, attempt=attempt,
               review_round=review_round, started_at=started_at, duration_ms=round((perf_counter() - start) * 1000),
               **{"outcome": "ok", **result})


def load_file(path):
    if not path.is_file():
        return []
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    return events


def load(run_dir):
    root = Path(run_dir)
    paths = [root / TIMING_FILE, *(phase / TIMING_FILE for phase in sorted(root.glob("[0-9][0-9]-*")))]
    return sorted((event for path in paths for event in load_file(path)), key=lambda event: event["started_at"])
