"""Playwright Fundamentals I — Navigation and Extraction (Day 3).

Demonstrates the six browser commands the agent actually uses:

1. launch / new_context
2. page.goto
3. locator + text_content
4. page.screenshot
5. context.request.get (API request context — cookies travel with the page)

Part A runs on a controlled static page so the locator work is deterministic.
Part B runs on the real FPL site: asserts the page title, takes a screenshot,
and fetches bootstrap-static through the request context. DOM extraction is
attempted but gracefully falls back to the API (FPL's class names change).

Run headless:  python scripts/pw_fundamentals.py
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

FPL_SITE = "https://fantasy.premierleague.com/"
BOOTSTRAP_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
SCREENSHOT_STATIC = Path("scripts/pw_static_screenshot.png")
SCREENSHOT_FPL = Path("scripts/pw_fpl_screenshot.png")

# Controlled static page for deterministic locator practice.
STATIC_HTML = """
<html><head><title>Practice Page</title></head>
<body>
  <h1 role="heading">FPL Practice Dashboard</h1>
  <p role="status">Players: 686</p>
  <ul class="players">
    <li class="player" data-id="1">
      <span class="name">Saka</span><span class="price">£8.0</span>
    </li>
    <li class="player" data-id="2">
      <span class="name">Haaland</span><span class="price">£14.5</span>
    </li>
  </ul>
</body></html>
"""


def part_a_static(page) -> None:
    """Locator + text_content on a controlled static page."""
    page.set_content(STATIC_HTML)
    page.screenshot(path=str(SCREENSHOT_STATIC), full_page=True)

    heading = page.locator('role=heading').first
    print("Static heading:", heading.text_content())

    count = page.locator('.player').count()
    print("Static player count:", count)

    first = page.locator('.player').first
    print("First player:", first.locator('.name').text_content(),
          "| price:", first.locator('.price').text_content())

    assert page.title() == "Practice Page"
    print("Part A (static page) complete.")


def part_b_fpl(page, context) -> None:
    """Real FPL site: title, screenshot, API request context."""
    page.goto(FPL_SITE, wait_until="domcontentloaded", timeout=60000)
    title = page.title()
    print("FPL page title:", title)
    assert "Fantasy" in title or "Premier League" in title, f"Unexpected title: {title}"

    page.screenshot(path=str(SCREENSHOT_FPL), full_page=True)

    # Try a DOM extraction of a heading; FPL class names change so we fall back.
    heading_text = None
    try:
        page.wait_for_selector("h1, h2, [role=heading]", timeout=8000)
        el = page.locator("h1, h2, [role=heading]").first
        heading_text = el.text_content()
    except Exception as exc:
        print("DOM heading extraction skipped:", exc)
    print("FPL heading:", heading_text)

    # The key trick: API request context shares cookies with the page.
    resp = context.request.get(BOOTSTRAP_URL)
    print("bootstrap-static via request context: HTTP", resp.status)
    assert resp.status == 200

    data = resp.json()
    players = len(data.get("elements", []))
    teams = len(data.get("teams", []))
    print(f"Players: {players} | Teams: {teams}")
    assert players > 0 and teams > 0

    print("Part B (FPL site) complete.")


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        part_a_static(page)
        part_b_fpl(page, context)

        context.close()
        browser.close()

    print("Playwright fundamentals complete.")


if __name__ == "__main__":
    main()
