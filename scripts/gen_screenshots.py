"""Generate submission evidence screenshots of the live FPL.bot agentic site.

Captures three meaningful screenshots required for the Devpost submission:
  1. The /agent page (browser runtime + interaction interface)
  2. The agent-network.json descriptor (conforming, public)
  3. The Worker /api/health endpoint (public API live)

Run: .venv/bin/python scripts/gen_screenshots.py
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

OUT_DIR = Path("docs/evidence-screenshots")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SITES = [
    ("agent-page", "https://fplbot-dashboard.fpl-bot.workers.dev/agent"),
    ("agent-network", "https://fplbot-dashboard.fpl-bot.workers.dev/agent-network.json"),
    ("worker-health", "https://fplbot-data-pipeline.fpl-bot.workers.dev/api/health"),
]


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

        for name, url in SITES:
            page.goto(url, wait_until="networkidle")
            out = OUT_DIR / f"{name}.png"
            page.screenshot(path=str(out), full_page=True)
            print(f"Saved {out} (from {url})")

        browser.close()
    print("Done.")


if __name__ == "__main__":
    main()
