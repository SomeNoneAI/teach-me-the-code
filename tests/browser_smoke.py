#!/usr/bin/env python3
"""Browser smoke test for a built teach-me-the-code deck (dev-only).

NOT part of the unittest suite: this script needs a real browser.
It is run by CI only (see .github/workflows/ci.yml, browser-smoke job).

Setup:
    pip install playwright
    playwright install chromium

Usage:
    python3 tests/browser_smoke.py [deck.html]

With no argument it loads the built English demo deck at
examples/parse-duration/deck-parse-duration.html. It steps through
every beat with the ArrowRight key, and fails if the page logs any
console error, throws any page error, or ever shows the text
"undefined".
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_DECK = REPO / "examples" / "parse-duration" / "deck-parse-duration.html"
MAX_STEPS = 300
STALL_LIMIT = 5


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright is not installed; run: pip install playwright "
              "&& playwright install chromium", file=sys.stderr)
        return 2

    deck = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_DECK
    if not deck.is_file():
        print("deck not found: %s (build it first)" % deck,
              file=sys.stderr)
        return 2

    problems = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.on("console", lambda msg: problems.append(
            "console error: " + msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: problems.append(
            "page error: " + str(exc)))
        page.goto(deck.as_uri())
        page.wait_for_timeout(500)

        def signature():
            parts = []
            for sel in ("#posLabel", "#curTitle"):
                loc = page.locator(sel)
                parts.append(loc.inner_text() if loc.count() else "")
            return " | ".join(parts)

        def check_undefined(where):
            text = page.locator("body").inner_text()
            if "undefined" in text:
                problems.append("'undefined' visible %s" % where)

        check_undefined("on load")
        prev = signature()
        stall = 0
        steps = 0
        for _ in range(MAX_STEPS):
            page.keyboard.press("ArrowRight")
            page.wait_for_timeout(120)
            steps += 1
            check_undefined("after step %d" % steps)
            sig = signature()
            if sig == prev:
                stall += 1
                if stall >= STALL_LIMIT:
                    break
            else:
                stall = 0
                prev = sig
        browser.close()

    if problems:
        print("browser smoke FAILED for %s:" % deck)
        for p in problems:
            print(" -", p)
        return 1
    print("browser smoke OK: %s (%d steps, no console errors, "
          "no 'undefined')" % (deck, steps))
    return 0


if __name__ == "__main__":
    sys.exit(main())
