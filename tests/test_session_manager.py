"""Offline tests for the session manager (no real FPL login required).

Validates storage_state persistence round-trip and the is_valid() status-code
logic using a mocked browser context.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from fplbot.agent.session_manager import SessionManager


class _FakeResponse:
    def __init__(self, status: int) -> None:
        self.status = status


class _FakeRequest:
    def __init__(self, status: int) -> None:
        self.status = status

    def get(self, url: str) -> _FakeResponse:
        self.last_url = url
        return _FakeResponse(self.status)


class _FakeContext:
    def __init__(self, status: int = 200) -> None:
        self.request = _FakeRequest(status)
        self.closed = False

    def storage_state(self) -> dict:
        return {
            "cookies": [],
            "origins": [{"origin": "https://fantasy.premierleague.com", "localStorage": []}],
        }

    def close(self) -> None:
        self.closed = True


def test_load_storage_state_returns_none_when_absent(tmp_path: Path) -> None:
    mgr = SessionManager(entry_id=1, storage_state_path=tmp_path / "state.json")
    assert mgr.load_storage_state() is None


def test_save_and_load_storage_state_round_trip(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    mgr = SessionManager(entry_id=1, storage_state_path=state_path)

    ctx = _FakeContext(status=200)
    mgr.save_storage_state(ctx)

    assert state_path.exists()
    loaded = mgr.load_storage_state()
    assert loaded is not None
    assert "cookies" in loaded
    assert "origins" in loaded


def test_is_valid_true_on_200(tmp_path: Path) -> None:
    mgr = SessionManager(entry_id=1, storage_state_path=tmp_path / "state.json")
    ctx = _FakeContext(status=200)
    assert mgr.is_valid(ctx) is True
    assert "/my-team/1/" in ctx.request.last_url


def test_is_valid_false_on_401(tmp_path: Path) -> None:
    mgr = SessionManager(entry_id=1, storage_state_path=tmp_path / "state.json")
    ctx = _FakeContext(status=401)
    assert mgr.is_valid(ctx) is False


def test_is_valid_false_on_403(tmp_path: Path) -> None:
    mgr = SessionManager(entry_id=1, storage_state_path=tmp_path / "state.json")
    ctx = _FakeContext(status=403)
    assert mgr.is_valid(ctx) is False


def test_close_sets_closed_and_stops(tmp_path: Path) -> None:
    mgr = SessionManager(entry_id=1, storage_state_path=tmp_path / "state.json")
    # Manually attach fake browser/playwright to exercise close() paths.
    ctx = _FakeContext()
    mgr._browser = SimpleNamespace(
        is_connected=lambda: True,
        close=lambda: setattr(ctx, "closed", True),
    )
    mgr._playwright = SimpleNamespace(stop=lambda: None)
    mgr.close()
    assert ctx.closed is True
    assert mgr._browser is None
    assert mgr._playwright is None


def test_my_team_url_contains_entry_id(tmp_path: Path) -> None:
    mgr = SessionManager(entry_id=42, storage_state_path=tmp_path / "state.json")
    assert "/my-team/42/" in mgr._my_team_url()


def test_start_browser_accepts_headless_param(tmp_path: Path) -> None:
    """_start_browser(headless=...) is honored (issue #30 fix)."""
    mgr = SessionManager(entry_id=1, storage_state_path=tmp_path / "state.json")
    # Manually attach a fake playwright to capture launch kwargs.
    launched = {}

    class _FakeBrowser:
        def __init__(self, headless: bool) -> None:
            self.headless = headless
            self._closed = False

        def is_connected(self) -> bool:
            return True

        def close(self) -> None:
            self._closed = True

    class _FakePlaywright:
        class chromium:  # noqa: N801  — mimics playwright's lowercase `.chromium` attribute
            @staticmethod
            def launch(headless: bool = True) -> _FakeBrowser:
                launched["headless"] = headless
                return _FakeBrowser(headless)

    mgr._playwright = _FakePlaywright()
    mgr._start_browser(headless=False)
    assert launched["headless"] is False
    mgr.close()


def test_ensure_session_allow_interactive_false_raises_without_state(tmp_path: Path) -> None:
    """ensure_session(allow_interactive=False) must raise RuntimeError instead of
    launching a headed browser when no storage_state exists (automated runs)."""
    mgr = SessionManager(entry_id=1, storage_state_path=tmp_path / "state.json")
    # Confirm no state file exists so the interactive path would otherwise trigger.
    assert mgr.load_storage_state() is None

    browser_launched = []
    mgr._start_browser = lambda headless=True: browser_launched.append(headless) or None

    try:
        mgr.ensure_session(headless=True, allow_interactive=False)
        assert False, "expected RuntimeError"
    except RuntimeError as exc:
        assert "interactive login disabled" in str(exc)
    # Browser must NOT have been launched.
    assert browser_launched == []
    mgr.close()
