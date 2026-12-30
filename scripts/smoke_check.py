"""Smoke check for the deployed FPL.bot dashboard + Worker API.

Run after every deploy to catch regressions before a visitor (or judge) does:

    python scripts/smoke_check.py

Exits non-zero if any check fails, printing the offending check.

Checks:
  1. Dashboard root (/) returns 200 HTML
  2. The JS bundle referenced in the HTML returns 200 (catches blank homepage
     caused by a missing/broken bundle — the useNavigate regression)
  3. Worker /api/health returns 200 JSON
  4. Worker /api/entry/123 returns 200 JSON with squad_size > 0 (catches the
     public-endpoint proxy regression)
  5. Worker /api/plan returns 200 JSON with chips_remaining (the field Home
     reads — caught by the API shape break regression)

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


def smoke_check(
    dashboard_url: str,
    worker_url: str,
    entry_id: int = 123,
) -> list[str]:
    failures: list[str] = []

    # ── 1. Dashboard root returns HTML ──────────────────────────────
    try:
        resp = _get(dashboard_url.rstrip("/") + "/")
        if resp.status_code != 200 or not resp.text.strip().lower().startswith("<!doctype"):
            failures.append(f"GET {dashboard_url}/ -> {resp.status_code} (expected HTML 200)")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"GET {dashboard_url}/ -> error: {exc}")
        return failures  # can't extract bundle without HTML

    # ── 2. JS bundle referenced in HTML returns 200 ─────────────────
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

    # ── 3. Worker /api/health returns 200 JSON ──────────────────────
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

    # ── 4. Worker /api/entry/<id> returns 200 JSON with squad ───────
    try:
        eresp = _get(f"{worker_url.rstrip('/')}/api/entry/{entry_id}")
        if eresp.status_code != 200:
            failures.append(f"GET /api/entry/{entry_id} -> {eresp.status_code} (expected 200)")
        else:
            edata = eresp.json()
            if edata.get("squad_size", 0) <= 0:
                failures.append(f"/api/entry/{entry_id} squad_size={edata.get('squad_size')} (expected >0)")
            if not edata.get("player_name"):
                failures.append(f"/api/entry/{entry_id} missing player_name")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"GET /api/entry/{entry_id}/ -> error: {exc}")

    # ── 5. Worker /api/plan returns 200 with chips_remaining ────────
    try:
        presp = _get(worker_url.rstrip("/") + "/api/plan")
        if presp.status_code != 200:
            failures.append(f"GET {worker_url}/api/plan -> {presp.status_code} (expected 200)")
        else:
            pdata = presp.json()
            if "chips_remaining" not in pdata:
                failures.append("/api/plan missing chips_remaining (Home reads it)")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"GET {worker_url}/api/plan -> error: {exc}")

    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke check the deployed FPL.bot dashboard + Worker")
    parser.add_argument("--dashboard-url", default="https://da32f83b.fplbot-dashboard.pages.dev")
    parser.add_argument("--worker-url", default="https://fplbot-data-pipeline.fpl-bot.workers.dev")
    parser.add_argument("--entry-id", type=int, default=123)
    args = parser.parse_args(argv)

    failures = smoke_check(args.dashboard_url, args.worker_url, args.entry_id)

    if failures:
        print("SMOKE CHECK FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1

    print("SMOKE CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
