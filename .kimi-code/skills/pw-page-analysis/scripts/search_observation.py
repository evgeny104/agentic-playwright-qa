"""Подтверждённые в Chromium наблюдения для сценариев Search с NVDA."""
import argparse
import json
import re
import sys
from pathlib import Path

from dom_inventory import analysis_page, record_browser, timing
from playwright.sync_api import Error, TimeoutError, expect

HOME_URL = "https://www.metatrader.com/"
SYMBOL_URL = re.compile(r"/en/symbols/nasdaq/nvda(?:/overview)?/?$")
RESULTS_URL = re.compile(r"/en/search(?:\?|$)")
EMPTY_TEXT = "Nothing found for your request"


def observe(page):
    header = page.get_by_role("banner")
    search = header.get_by_role("searchbox")
    observations = []
    with timing.measure("browser", "search_suggestions", timeout_errors=(TimeoutError,)):
        for query, text in (
            ("$NVDA", "$NVDA - NVIDIA Corporation"),
            ("NVDA", "NVDA (NASDAQ): NVIDIA Corporation"),
        ):
            search.fill(query)
            suggestion = header.get_by_role("link", name=re.compile(re.escape(text) + r"$"))
            expect(suggestion).to_be_visible(timeout=10000)
            observations.append({
                "query": query,
                "suggestion": suggestion.inner_text(),
                "destination": suggestion.get_attribute("href"),
            })

    with timing.measure("browser", "search_open_symbol", timeout_errors=(TimeoutError,)):
        suggestion.click()
        expect(page).to_have_url(SYMBOL_URL, timeout=10000)
        heading = page.get_by_role("heading", level=1, name=re.compile("NVDA", re.IGNORECASE)).first
        expect(heading).to_be_visible(timeout=10000)
        expect(page).to_have_title(re.compile("NVDA|NVIDIA", re.IGNORECASE))
        symbol = {"url": page.url, "heading": heading.inner_text(), "title": page.title()}

    with timing.measure("browser", "search_empty_result", timeout_errors=(TimeoutError,)):
        page.go_back(wait_until="domcontentloaded")
        search.fill("$NVDAZ")
        search.press("Enter")
        expect(page).to_have_url(RESULTS_URL, timeout=10000)
        results = page.get_by_role("main")
        expect(results.get_by_role("searchbox")).to_have_value("$NVDAZ")
        message = results.get_by_text(EMPTY_TEXT, exact=True)
        expect(message).to_be_visible(timeout=10000)
        empty_result = {"query": "$NVDAZ", "url": page.url, "message": message.inner_text()}

    return {"home_url": HOME_URL, "suggestions": observations, "symbol": symbol, "empty_result": empty_result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="файл для наблюдений в каталоге фазы анализа")
    parser.add_argument("--run-dir", type=Path, help="каталог запуска для timings.jsonl")
    args = parser.parse_args()
    try:
        with (
            record_browser(args.run_dir),
            timing.measure("tool", "search_observation", timeout_errors=(TimeoutError,)),
            analysis_page(HOME_URL) as page,
        ):
            result = observe(page)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (AssertionError, Error, OSError, ValueError) as exc:
        print(f"Не удалось подтвердить сценарии Search: {str(exc).splitlines()[0]}", file=sys.stderr)
        return 2
    print(f"Наблюдения Search записаны: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
