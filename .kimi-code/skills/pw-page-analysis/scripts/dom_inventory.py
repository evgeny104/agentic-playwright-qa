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

from playwright.sync_api import Error, TimeoutError, sync_playwright

NAV_TIMEOUT_MS = 30000
NETWORKIDLE_TIMEOUT_MS = 10000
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
    return parser.parse_args()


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


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args()
    result = {"url": args.url, "final_url": "", "title": "", "elements": [], "notes": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            try:
                page.goto(args.url, timeout=NAV_TIMEOUT_MS, wait_until="domcontentloaded")
            except TimeoutError:
                print("Таймаут навигации — инвентарь по частично загруженной странице",
                      file=sys.stderr)
            try:
                page.wait_for_load_state("networkidle", timeout=NETWORKIDLE_TIMEOUT_MS)
            except TimeoutError:
                print("networkidle не наступил — продолжаем с текущим DOM", file=sys.stderr)
            result["final_url"] = page.url
            result["title"] = page.title()
            result["elements"], result["notes"] = collect_elements(page, args.max_per_kind)
        except Error as exc:
            print(f"Ошибка playwright: {exc}", file=sys.stderr)
            return 2
        finally:
            browser.close()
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
