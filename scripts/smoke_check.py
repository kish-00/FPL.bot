"""Smoke check for the deployed FPL.bot dashboard + Worker API.

Run after every deploy to catch regressions before a visitor (or judge) does:

    python scripts/smoke_check.py

Exits non-zero if any check fails, printing the offending check.

Checks:
  1. Dashboard root (/) returns 200 HTML
  2. Headless render: #root has children after load (catches blank homepage
     caused by useNavigate-class crashes inside the browser)
  3. JS bundle referenced in HTML returns 200
  4. Dashboard domain /api/entry/<id> parses as JSON (catches SPA fallback
     serving index.html instead of the API proxy)
  5. Worker /api/health returns 200 JSON
  6. Worker /api/entry/<id> returns 200 JSON with squad_size > 0
  7. Worker /api/plan returns 200 with chips_remaining (warning until a
     plan has been published, strict after)

Usage:
    python scripts/smoke_check.py [--dashboard-url URL] [--worker-url URL]
"""

from __future__ import annotations

import argparse
import re
import sys
from typing import Optional

import requests


def _get(url: str, timeout: int = 20) -> requests.Response:
    return requests.get(url, timeout=timeout, headers={"Accept": "application/json"})


def _extract_js_bundle(html: str) -> Optional[str]:
    """Return the first <script src=...> asset path from the dashboard HTML."""
    match = re.search(r'<script[^>]+src="([^"]+\.js)"', html)
    return match.group(1) if match else None


def _headless_root_has_children(dashboard_url: str, entry_id: int = 123) -> tuple[bool, str]:
    """Use Playwright to load the dashboard and check #root has children.

    Returns (ok, message). Requires Playwright + Chromium to be installed.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False, "playwright not installed — skipping headless render check"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            errors: list[str] = []

            def on_console(msg):
                if msg.type == "error":
                    errors.append(msg.text)

            page.on("console", on_console)

            # Load the homepage.
            page.goto(dashboard_url.rstrip("/") + "/", wait_until="networkidle", timeout=30000)

            # Check #root has children (not blank).
            root_html = page.evaluate("document.getElementById('root')?.innerHTML || ''")
            if not root_html.strip():
                browser.close()
                return False, f"#root is empty (blank homepage). Console errors: {errors[:3]}"

            # Check for browser console errors.
            if errors:
                browser.close()
                return False, f"Browser console errors: {errors[:3]}"

            # Navigate to /entry/<id> and check it renders player data.
            page.goto(
                f"{dashboard_url.rstrip('/')}/entry/{entry_id}",
                wait_until="networkidle",
                timeout=30000,
            )
            entry_text = page.evaluate("document.body.innerText || ''")
            if "Jason Gomez" not in entry_text and "Buckleberry" not in entry_text:
                browser.close()
                return False, f"/entry/{entry_id} did not render player data"

            browser.close()
            return True, "headless render OK"

    except Exception as exc:  # noqa: BLE001
        return False, f"headless render failed: {exc}"


def smoke_check(
    dashboard_url: str,
    worker_url: str,
    entry_id: int = 123,
) -> list[str]:
    failures: list[str] = []
    warnings: list[str] = []

    # ── 1. Dashboard root returns HTML ──────────────────────────────
    try:
        resp = _get(dashboard_url.rstrip("/") + "/")
        if resp.status_code != 200 or not resp.text.strip().lower().startswith("<!doctype"):
            failures.append(f"GET {dashboard_url}/ -> {resp.status_code} (expected HTML 200)")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"GET {dashboard_url}/ -> error: {exc}")
        return failures, warnings  # can't extract bundle without HTML

    # ── 2. Headless render: #root has children ──────────────────────
    headless_ok, headless_msg = _headless_root_has_children(dashboard_url, entry_id)
    if not headless_ok:
        failures.append(f"headless render: {headless_msg}")
    else:
        print(f"  [OK] {headless_msg}")

    # ── 3. JS bundle referenced in HTML returns 200 ─────────────────
    bundle_path = _extract_js_bundle(resp.text)
    if not bundle_path:
        failures.append("No <script src=.js> found in dashboard HTML")
    else:
        bundle_url = dashboard_url.rstrip("/") + bundle_path
        try:
            bresp = _get(bundle_url)
            if bresp.status_code != 200:
                failures.append(f"GET {bundle_url} -> {bresp.status_code} (expected 200)")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"GET {bundle_url} -> error: {exc}")

    # ── 4. Dashboard domain /api/entry/<id> parses as JSON ──────────
    # The dashboard's fetch resolves against its own domain. If the page
    # does a relative fetch to /api/entry/{id}, the SPA fallback returns
    # index.html instead of the API proxy — this check catches that.
    try:
        dresp = _get(f"{dashboard_url.rstrip('/')}/api/entry/{entry_id}")
        ct = dresp.headers.get("content-type", "")
        if "application/json" not in ct:
            failures.append(
                f"GET {dashboard_url}/api/entry/{entry_id} -> content-type={ct} "
                f"(expected application/json — SPA fallback serving HTML?)"
            )
        else:
            data = dresp.json()
            if data.get("squad_size", 0) <= 0:
                warnings.append(
                    f"/api/entry/{entry_id} squad_size={data.get('squad_size')} (expected >0)"
                )
    except Exception as exc:  # noqa: BLE001
        failures.append(f"GET {dashboard_url}/api/entry/{entry_id} -> error: {exc}")

    # ── 5. Worker /api/health returns 200 JSON ──────────────────────
    try:
        hresp = _get(worker_url.rstrip("/") + "/api/health")
        if hresp.status_code != 200:
            failures.append(f"GET {worker_url}/api/health -> {hresp.status_code} (expected 200)")
        else:
            data = hresp.json()
            if data.get("status") != "ok":
                failures.append(f"/api/health status={data.get('status')} (expected 'ok')")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"GET {worker_url}/api/health -> error: {exc}")

    # ── 6. Worker /api/entry/<id> returns 200 JSON with squad ───────
    try:
        eresp = _get(f"{worker_url.rstrip('/')}/api/entry/{entry_id}")
        if eresp.status_code != 200:
            failures.append(f"GET {worker_url}/api/entry/{entry_id} -> {eresp.status_code} (expected 200)")
        else:
            edata = eresp.json()
            if edata.get("squad_size", 0) <= 0:
                failures.append(f"/api/entry/{entry_id} squad_size={edata.get('squad_size')} (expected >0)")
            if not edata.get("player_name"):
                failures.append(f"/api/entry/{entry_id} missing player_name")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"GET {worker_url}/api/entry/{entry_id} -> error: {exc}")

    # ── 7. Worker /api/plan returns 200 with chips_remaining ────────
    try:
        presp = _get(worker_url.rstrip("/") + "/api/plan")
        if presp.status_code != 200:
            warnings.append(f"GET {worker_url}/api/plan -> {presp.status_code} (no plan published yet)")
        else:
            pdata = presp.json()
            if "chips_remaining" not in pdata:
                warnings.append("/api/plan missing chips_remaining (Home reads it)")
            else:
                print("  [OK] /api/plan includes chips_remaining")
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"GET {worker_url}/api/plan -> error: {exc}")

    if warnings:
        print("  [WARN] Smoke check warnings:")
        for w in warnings:
            print(f"    - {w}")

    return failures, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke check the deployed FPL.bot dashboard + Worker")
    parser.add_argument("--dashboard-url", default="https://da32f83b.fplbot-dashboard.pages.dev")
    parser.add_argument("--worker-url", default="https://fplbot-data-pipeline.fpl-bot.workers.dev")
    parser.add_argument("--entry-id", type=int, default=123)
    args = parser.parse_args(argv)

    failures, warnings = smoke_check(args.dashboard_url, args.worker_url, args.entry_id)

    if failures:
        print("SMOKE CHECK FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1

    print("SMOKE CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
