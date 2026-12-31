"""Authenticated session persistence for FPL (Day 4).

Captures the FPL login session once (headed, interactive), stores it in
``storage_state.json`` (gitignored — credentials, never committed), and reuses
it headlessly for authenticated endpoints such as ``/my-team/{entry_id}/``.

The rest of the pipeline stays public-data-only; only this module touches the
login session, isolating breakage if FPL's login flow changes.
"""

from __future__ import annotations

import contextlib
import json
import time
from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Playwright, sync_playwright

from fplbot.config import settings

STORAGE_STATE_PATH = Path("data/storage_state.json")
FPL_LOGIN_URL = "https://users.premierleague.com/accounts/login/"
MY_TEAM_ENDPOINT = "/my-team/{entry_id}/"

# How long to wait for a manual interactive login before giving up.
LOGIN_POLL_INTERVAL = 2.0  # seconds
LOGIN_TIMEOUT = 90.0  # seconds


class SessionManager:
    """Manage an authenticated FPL browser session.

    Args:
        entry_id: The manager's FPL entry id (used for /my-team/ validation).
        storage_state_path: Where to persist cookies + localStorage.
    """

    def __init__(
        self,
        entry_id: int,
        storage_state_path: Path | None = None,
    ) -> None:
        self.entry_id = entry_id
        self.storage_state_path = storage_state_path or STORAGE_STATE_PATH
        self.storage_state_path.parent.mkdir(parents=True, exist_ok=True)
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    # ── persistence helpers ─────────────────────────────────────────────

    def load_storage_state(self) -> dict | None:
        """Load the saved cookies/localStorage, or None if absent/invalid."""
        if not self.storage_state_path.exists():
            return None
        try:
            return json.loads(self.storage_state_path.read_text())
        except (OSError, json.JSONDecodeError):
            return None

    def save_storage_state(self, context: BrowserContext) -> None:
        """Persist the current browser context (cookies + localStorage) to disk."""
        state = context.storage_state()
        self.storage_state_path.write_text(json.dumps(state, indent=2))

    # ── session validity ────────────────────────────────────────────────

    def _my_team_url(self) -> str:
        return settings.fpl_api_base_url.rstrip("/") + MY_TEAM_ENDPOINT.format(
            entry_id=self.entry_id
        )

    def is_valid(self, context: BrowserContext) -> bool:
        """Return True if the authenticated session can read /my-team/."""
        try:
            resp = context.request.get(self._my_team_url())
        except Exception:
            return False
        return resp.status == 200

    # ── lifecycle ───────────────────────────────────────────────────────

    def _start_browser(self, headless: bool = True) -> Browser:
        if self._playwright is None:
            self._playwright = sync_playwright().start()
        if self._browser is None or not self._browser.is_connected():
            self._browser = self._playwright.chromium.launch(headless=headless)
        return self._browser

    def close(self) -> None:
        """Close the browser and stop the playwright instance."""
        if self._browser is not None:
            with contextlib.suppress(Exception):
                self._browser.close()
            self._browser = None
        if self._playwright is not None:
            with contextlib.suppress(Exception):
                self._playwright.stop()
            self._playwright = None

    # ── public API ──────────────────────────────────────────────────────

    def ensure_session(
        self,
        headless: bool = True,
        force_relogin: bool = False,
        allow_interactive: bool = True,
    ) -> BrowserContext:
        """Return a browser context with a valid authenticated session.

        Flow:
          1. If a storage_state exists and we are not forcing re-login, reuse it
             in a headless context and validate against /my-team/.
          2. If validation fails (401/403) or no state exists, launch a headed
             browser for a one-time interactive login, save storage_state, and
             validate again — unless ``allow_interactive`` is False, in which
             case a ``RuntimeError`` is raised so the caller can fall back to
             public picks (no headed browser in automated runs).

        The caller owns the returned context and should call :meth:`close` when
        done to release the browser and playwright.
        """
        # Short-circuit: if interactive login is disabled and there's no usable
        # storage_state, don't even launch a browser — fall straight back to
        # public picks (no headed browser in automated runs).
        if not allow_interactive and (force_relogin or self.load_storage_state() is None):
            raise RuntimeError(
                f"No valid storage_state for entry {self.entry_id}; "
                "interactive login disabled — falling back to public picks."
            )

        browser = self._start_browser(headless=headless)

        # --- Try reusing an existing session ---------------------------------
        if not force_relogin and self.load_storage_state() is not None:
            context = browser.new_context(
                storage_state=str(self.storage_state_path),
                viewport={"width": 1920, "height": 1080},
            )
            if self.is_valid(context):
                return context
            print("[session] saved session expired (non-200 on /my-team/); re-capturing")
            context.close()

        if not allow_interactive:
            self.close()
            raise RuntimeError(
                f"No valid storage_state for entry {self.entry_id}; "
                "interactive login disabled — falling back to public picks."
            )

        # --- Interactive one-time login capture ------------------------------
        # new_context() does not accept `headless`; launch a headed browser
        # for the capture path instead (issue #30).
        print("[session] launching headed browser for interactive login")
        print(f"    -> Log in at {FPL_LOGIN_URL}, then the script will detect success.")
        self.close()
        headed_browser = self._start_browser(headless=False)
        context = headed_browser.new_context(
            viewport={"width": 1920, "height": 1080},
        )
        page = context.new_page()
        page.goto(FPL_LOGIN_URL, wait_until="domcontentloaded", timeout=60000)

        # Poll /my-team/ until the login takes effect (robust to DOM changes).
        deadline = time.time() + LOGIN_TIMEOUT
        while time.time() < deadline:
            if self.is_valid(context):
                break
            time.sleep(LOGIN_POLL_INTERVAL)
        else:
            self.close()
            raise RuntimeError(
                "Interactive login not detected within timeout. "
                "Log in to FPL in the opened browser and re-run."
            )

        self.save_storage_state(context)
        print(f"[session] storage_state saved to {self.storage_state_path}")
        assert self.is_valid(context), "session invalid even after login capture"
        return context


def capture_session(entry_id: int, headless: bool = False) -> None:
    """Convenience: capture and validate a session, then close.

    Intended for the one-time interactive login run (Day 4).
    """
    mgr = SessionManager(entry_id=entry_id)
    try:
        _ctx = mgr.ensure_session(headless=headless, force_relogin=True)
        print("[session] my-team authenticated OK")
    finally:
        mgr.close()
