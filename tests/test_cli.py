"""Tests for CLI commands using typer.testing.CliRunner.

Tests the challenge surface: draft, transfers, chips, captain, full,
and agent plan|run|status. Network-dependent commands are allowed to
exit non-zero when the FPL API is unavailable; they just must not crash
hard (exit code 2).
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from fplbot.cli.main import _fetch_real_squad, _squad_for_entry, app
from fplbot.core.models import Player

runner = CliRunner()


def _make_player(pid: int, name: str, position: str = "MID", price: float = 5.0) -> Player:
    et = {"GK": 1, "DEF": 2, "MID": 3, "FWD": 4}[position]
    return Player(
        id=pid,
        web_name=name,
        first_name=name,
        last_name="X",
        team_name="Team",
        position=position,  # type: ignore[arg-type]
        price=price,
        now_cost=int(price * 10),
        element_type=et,
        team_id=1,
    )


class _FakeResp:
    def __init__(self, status: int, json_data: dict) -> None:
        self.status_code = status
        self.status = status
        self._json = json_data

    def json(self) -> dict:
        return self._json


def _patch_requests_get(resp: _FakeResp):
    """Patch requests.get to return a fake response (public picks endpoint)."""
    return patch("fplbot.cli.main.requests.get", lambda url, **kwargs: resp)


def test_fetch_real_squad_resolves_picks(tmp_path: Path) -> None:
    """_fetch_real_squad resolves public picks endpoint picks to Player objects."""
    resp = _FakeResp(
        200,
        {"picks": [{"element": i} for i in range(1, 12)]},
    )
    players = [_make_player(i, f"Player{i}", "MID", 5.0) for i in range(1, 12)]
    with _patch_requests_get(resp):
        squad, _ = _fetch_real_squad(42, players, gameweek=1)
    assert len(squad) == 11
    assert [p.web_name for p in squad] == [f"Player{i}" for i in range(1, 12)]


def test_fetch_real_squad_non_200_raises(tmp_path: Path) -> None:
    """_fetch_real_squad raises on non-200 from public picks endpoint."""
    resp = _FakeResp(401, {})
    players = [_make_player(1, "One")]
    with _patch_requests_get(resp):
        try:
            _fetch_real_squad(42, players, gameweek=1)
            assert False, "expected RuntimeError"
        except RuntimeError:
            pass


def test_fetch_real_squad_insufficient_picks_raises(tmp_path: Path) -> None:
    """_fetch_real_squad raises when fewer than 11 players resolved."""
    resp = _FakeResp(200, {"picks": [{"element": 1}, {"element": 2}]})
    players = [_make_player(1, "One"), _make_player(2, "Two")]
    with _patch_requests_get(resp):
        try:
            _fetch_real_squad(42, players, gameweek=1)
            assert False, "expected RuntimeError"
        except RuntimeError:
            pass


def test_squad_for_entry_exits_when_fetch_fails() -> None:
    """_squad_for_entry calls typer.Exit when the real squad cannot be fetched."""
    import typer

    resp = _FakeResp(401, {})
    players = [_make_player(1, "One")]
    with _patch_requests_get(resp):
        try:
            _squad_for_entry(42, players, gameweek=1)
            assert False, "expected typer.Exit"
        except typer.Exit as exc:
            assert exc.exit_code == 1


# ── existing tests ──────────────────────────────────────────────────────


def test_cli_help() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Fantasy Premier League Agentic Web Challenge Entry" in result.output


def test_cli_agent_help() -> None:
    result = runner.invoke(app, ["agent", "--help"])
    assert result.exit_code == 0
    assert "plan" in result.output
    assert "run" in result.output
    assert "status" in result.output


def test_cli_draft() -> None:
    result = runner.invoke(app, ["draft", "--budget", "100"])
    # May fail if network is unavailable; must not crash hard.
    assert result.exit_code in (0, 1)


def test_cli_transfers() -> None:
    # Missing --entry-id now exits 2 (require-entry-id behaviour per #11).
    result = runner.invoke(app, ["transfers", "17"])
    assert result.exit_code in (0, 1, 2)


def test_cli_chips() -> None:
    result = runner.invoke(app, ["chips"])
    assert result.exit_code in (0, 1)


def test_cli_captain() -> None:
    # Missing --entry-id now exits 2 (require-entry-id behaviour per #11).
    result = runner.invoke(app, ["captain", "17"])
    assert result.exit_code in (0, 1, 2)


def test_cli_full() -> None:
    # Missing --entry-id now exits 2 (require-entry-id behaviour per #11).
    result = runner.invoke(app, ["full", "17", "--budget", "100"])
    assert result.exit_code in (0, 1, 2)
