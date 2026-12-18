"""Инвентарь интерактивных элементов страницы для page-analyst.

Headless-запуск вне pytest, поэтому --headed из pytest.ini не влияет:
    python dom_inventory.py <url> [--out inventory.json] [--max-per-kind 50]

Выход JSON: {url, final_url, title, elements: [{id, kind, name, selector_hint, states}],
notes}. Только playwright + stdlib, новых зависимостей нет.
"""
import argparse
import json
import os
import sys
from contextlib import contextmanager, nullcontext
from pathlib import Path

from playwright.sync_api import Error, TimeoutError, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "harness" / "tools"))
import timing

NAV_TIMEOUT_MS = 30000
ELEMENT_TIMEOUT_MS = 5000
NAME_LIMIT = 80

QUERIES = (
    ("link", "a[href]"),
    ("button", "button, [role='button']"),
    ("input", "input, textarea, select"),
    ("heading", "h1, h2, h3"),
    ("table", "table"),
    ("form", "form"),
    ("image", "img[alt]"),
)

ROLE_BY_KIND = {
    "link": "link",
    "button": "button",
    "input": "textbox",
    "heading": "heading",
    "image": "img",
}


def parse_args():
    parser = argparse.ArgumentParser(description="Инвентарь элементов страницы")
    parser.add_argument("url", help="URL страницы")
    parser.add_argument("--out", help="файл для JSON (по умолчанию — stdout)")
    parser.add_argument("--max-per-kind", type=int, default=50)
    parser.add_argument("--ready-heading", help="точное имя обязательного заголовка страницы")
    parser.add_argument("--ready-text", action="append", default=[], help="обязательный видимый текст; повторяемый")
    parser.add_argument("--section-labels", help="CSS для сбора видимых названий тематических разделов")
    parser.add_argument("--navigation-timeout-ms", type=int, default=NAV_TIMEOUT_MS)
    parser.add_argument("--element-timeout-ms", type=int, default=ELEMENT_TIMEOUT_MS)
    parser.add_argument("--run-dir", type=Path, help="каталог запуска для timings.jsonl")
    args = parser.parse_args()
    if min(args.max_per_kind, args.navigation_timeout_ms, args.element_timeout_ms) <= 0:
        parser.error("Лимит элементов и тайм-ауты должны быть положительными.")
    return args


def extract_name(item):
    try:
        for attr in ("aria-label", "placeholder", "alt", "title"):
            value = item.get_attribute(attr)
            if value and value.strip():
                return " ".join(value.split())[:NAME_LIMIT]
        text = item.inner_text(timeout=1000)
    except Error:
        return ""
    return " ".join(text.split())[:NAME_LIMIT]


def selector_hint(kind, name):
    role = ROLE_BY_KIND.get(kind)
    if role and name:
        return f'get_by_role("{role}", name="{name}")'
    return ""


def describe_element(item, kind, seq):
    states = []
    try:
        if item.is_visible():
            states.append("visible")
        if kind in ("button", "input") and item.is_enabled():
            states.append("enabled")
    except Error:
        states.append("detached")
    name = extract_name(item)
    return {
        "id": f"el-{seq:02d}",
        "kind": kind,
        "name": name,
        "selector_hint": selector_hint(kind, name),
        "states": states,
    }


def collect_elements(page, max_per_kind):
    elements = []
    notes = []
    seq = 0
    for kind, selector in QUERIES:
        locator = page.locator(selector)
        count = locator.count()
        for index in range(min(count, max_per_kind)):
            seq += 1
            elements.append(describe_element(locator.nth(index), kind, seq))
        if count > max_per_kind:
            notes.append(f"{kind}: показано {max_per_kind} из {count}")
    return elements, notes


@contextmanager
def analysis_page(url, navigation_timeout_ms=NAV_TIMEOUT_MS, element_timeout_ms=ELEMENT_TIMEOUT_MS):
    """Одна страница для инвентаризации и необходимых взаимодействий."""
    with sync_playwright() as playwright:
        with timing.measure("browser", "chromium_launch"):
            browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.set_default_timeout(element_timeout_ms)
            with timing.measure("browser", "navigation", timeout_errors=(TimeoutError,)):
                page.goto(url, timeout=navigation_timeout_ms, wait_until="domcontentloaded")
            yield page
        finally:
            browser.close()


def snapshot(page, url, max_per_kind, ready_heading=None, ready_text=(), section_labels=None):
    notes = []
    with timing.measure("browser", "element_readiness", timeout_errors=(TimeoutError,)):
        page.locator("body").wait_for(state="visible")
        if ready_heading:
            page.get_by_role("heading", name=ready_heading, exact=True).filter(visible=True).first.wait_for()
            notes.append(f"Виден заголовок: {ready_heading}")
        for value in ready_text:
            page.get_by_text(value, exact=True).filter(visible=True).first.wait_for()
            notes.append(f"Виден текст: {value}")
    with timing.measure("browser", "dom_inventory"):
        elements, truncated = collect_elements(page, max_per_kind)
        if section_labels:
            labels = page.locator(section_labels).filter(visible=True).all_text_contents()
            notes.extend(
                f"Видимый раздел: {' '.join(label.split())}" for label in labels[:max_per_kind] if label.strip()
            )
    return {"url": url, "final_url": page.url, "title": page.title(), "elements": elements,
            "notes": notes + truncated}


def record_browser(run_dir):
    if run_dir is None:
        return nullcontext()
    if run_dir.name == "01-analysis":
        run_dir = run_dir.parent
    state_path = run_dir / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    return timing.collect(run_dir, "analysis", state.get("attempt", 1), state.get("review_round", 1),
                          source="playwright")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args()
    try:
        with (
            record_browser(args.run_dir),
            timing.measure("tool", "dom_inventory", timeout_errors=(TimeoutError,)),
            analysis_page(args.url, args.navigation_timeout_ms, args.element_timeout_ms) as page,
        ):
            result = snapshot(page, args.url, args.max_per_kind, args.ready_heading, args.ready_text,
                              args.section_labels)
    except TimeoutError as exc:
        print(f"Таймаут готовности страницы: {exc}", file=sys.stderr)
        return 2
    except (Error, OSError, ValueError, KeyError) as exc:
        print(f"Не удалось собрать DOM-инвентарь: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(payload + "\n")
        print(f"Записано: {args.out} (элементов: {len(result['elements'])})")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
