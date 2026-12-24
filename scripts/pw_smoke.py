"""Playwright smoke test for Day 1 of the agentic web challenge.

Navigates to the FPL site, asserts the page title, fetches one API endpoint
through Playwright's browser request context (cookies travel automatically),
and saves a screenshot. Runs headless.
"""

from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

FPL_SITE = "https://fantasy.premierleague.com/"
BOOTSTRAP_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
SCREENSHOT = Path("scripts/pw_smoke_screenshot.png")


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

        # Navigate to the FPL site and assert the title.
        page.goto(FPL_SITE, wait_until="networkidle")
        title = page.title()
        print(f"Page title: {title!r}")
        assert "Fantasy" in title or "Premier League" in title, f"Unexpected title: {title}"

        # Call bootstrap-static through the browser request context so cookies
        # travel with the request (the key trick for authenticated endpoints).
        resp = context.request.get(BOOTSTRAP_URL)
        print(f"bootstrap-static HTTP status: {resp.status}")
        assert resp.status == 200, f"Expected 200, got {resp.status}"

        data = resp.json()
        players = len(data.get("elements", []))
        teams = len(data.get("teams", []))
        events = data.get("events", [])
        next_gw = next((e for e in events if e.get("is_next")), None)
        print(f"Players: {players} | Teams: {teams}")
        if next_gw:
            print(f"Next gameweek: {next_gw['id']} | deadline: {next_gw.get('deadline_time')}")

        # Save a screenshot for the evidence package.
        page.screenshot(path=str(SCREENSHOT), full_page=True)
        print(f"Screenshot saved: {SCREENSHOT}")

        context.close()
        browser.close()

    print("Smoke test passed.")


if __name__ == "__main__":
    main()
