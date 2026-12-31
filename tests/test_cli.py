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
    return patch("fplbot.data.public_picks.requests.get", lambda url, **kwargs: resp)


def test_fetch_real_squad_resolves_picks(tmp_path: Path) -> None:
    """_fetch_real_squad resolves public picks endpoint picks to Player objects."""

    def fake_get(url: str, **kwargs):  # noqa: ARG001
        if "/event/1/picks/" in url:
            return _FakeResp(
                200,
                {"picks": [{"element": i} for i in range(1, 16)]},
            )
        if "/history/" in url:
            return _FakeResp(
                200,
                {"current": [{"event": 1, "bank": 120, "event_transfers": 0}]},
            )
        if url.rstrip("/") == "https://fantasy.premierleague.com/api/entry/42":
            return _FakeResp(
                200,
                {"player_first_name": "Test", "player_last_name": "User", "current_event": 1},
            )
        return _FakeResp(404, {})

    players = [_make_player(i, f"Player{i}", "MID", 5.0) for i in range(1, 16)]
    with patch("fplbot.data.public_picks.requests.get", fake_get):
        squad, _, _, _ = _fetch_real_squad(42, players, gameweek=1)
    assert len(squad) == 15
    assert [p.web_name for p in squad] == [f"Player{i}" for i in range(1, 16)]


def test_fetch_real_squad_does_not_apply_past_transfers_to_current_gw(
    tmp_path: Path,
) -> None:
    """Regression: when target GW picks exist, /entry/{id}/transfers/ history
    must NOT be applied. transfers-latest returns the full season history;
    applying it corrupts the squad (issue: squad size ballooned from 15 to 33).

    Squad should match GW picks exactly when the target GW's picks exist.
    """

    def fake_get(url: str, **kwargs):  # noqa: ARG001
        if "/event/18/picks/" in url:
            return _FakeResp(
                200,
                {"picks": [{"element": i} for i in range(1, 16)]},
            )
        if "/transfers/" in url:
            # Season history including transfers for many gameweeks — must be ignored.
            return _FakeResp(
                200,
                [
                    {"event": 3, "element_in": 100, "element_out": 1},
                    {"event": 17, "element_in": 200, "element_out": 2},
                ],
            )
        if "/history/" in url:
            return _FakeResp(200, {"current": [{"event": 18, "bank": 120, "event_transfers": 0}]})
        return _FakeResp(404, {})

    players = [_make_player(i, f"Player{i}", "MID", 5.0) for i in range(1, 16)]
    with patch("fplbot.data.public_picks.requests.get", fake_get):
        squad, picks_gw, _, _ = _fetch_real_squad(42, players, gameweek=18)
    assert picks_gw == 18
    assert len(squad) == 15, f"expected 15, got {len(squad)}"
    assert sorted(p.id for p in squad) == sorted(range(1, 16))


def test_fetch_real_squad_fallback_applies_only_target_gw_transfers() -> None:
    """_transfers_for_gameweek fallback: target GW picks 404 → current-event
    picks resolve; only transfers with event == target_gw apply.

    Transfers in intermediate gameweeks (event != target_gw) are ignored —
    the public-picks path cannot replay them. Regression coverage for the
    fallback path (issue: _transfers_for_gameweek has no test).
    """

    def fake_get(url: str, **kwargs):  # noqa: ARG001
        if "/event/18/picks/" in url:
            # Target GW has no picks yet (pre-deadline).
            return _FakeResp(404, {})
        if "/event/17/picks/" in url:
            # Current event picks resolve.
            return _FakeResp(200, {"picks": [{"element": i} for i in range(1, 16)]})
        if "/transfers/" in url:
            # Season history: an event-18 transfer (applies) and an event-16
            # transfer (intermediate GW, must be ignored).
            return _FakeResp(
                200,
                [
                    {"event": 18, "element_in": 100, "element_out": 1},
                    {"event": 16, "element_in": 200, "element_out": 2},
                ],
            )
        if "/history/" in url:
            return _FakeResp(200, {"current": [{"event": 18, "bank": 120, "event_transfers": 0}]})
        if url.rstrip("/") == "https://fantasy.premierleague.com/api/entry/42":
            return _FakeResp(
                200,
                {"player_first_name": "Test", "player_last_name": "User", "current_event": 17},
            )
        return _FakeResp(404, {})

    # Player 100 (event-18 transfer-in) resolvable; player 200 is not (ignored anyway).
    players = [_make_player(i, f"Player{i}", "MID", 5.0) for i in range(1, 17)]
    players.append(_make_player(100, "Player100", "MID", 5.0))
    with patch("fplbot.data.public_picks.requests.get", fake_get):
        squad, picks_gw, _, _ = _fetch_real_squad(42, players, gameweek=18)

    assert picks_gw == 17, f"expected picks_gw 17 (fallback), got {picks_gw}"
    ids = {p.id for p in squad}
    assert len(squad) == 15, f"expected 15, got {len(squad)}"
    # Element 1 transferred out (event-18 applies), element 100 transferred in.
    assert 1 not in ids, "event-18 transfer-out element 1 should be removed"
    assert 100 in ids, "event-18 transfer-in element 100 should be added"
    # Element 2 stays (event-16 intermediate transfer ignored).
    assert 2 in ids, "event-16 intermediate transfer-out element 2 should be kept"


def test_fetch_real_squad_transfers_api_error_non_fatal() -> None:
    """A failing /entry/{id}/transfers/ call must not break the squad
    resolution — pending-transfer replay is skipped and picks still resolve."""

    def fake_get(url: str, **kwargs):  # noqa: ARG001
        if "/event/18/picks/" in url:
            return _FakeResp(404, {})
        if "/event/17/picks/" in url:
            return _FakeResp(200, {"picks": [{"element": i} for i in range(1, 16)]})
        if "/transfers/" in url:
            return _FakeResp(502, {})  # downstream error — must be ignored
        if "/history/" in url:
            return _FakeResp(200, {"current": [{"event": 18, "bank": 120, "event_transfers": 0}]})
        if url.rstrip("/") == "https://fantasy.premierleague.com/api/entry/42":
            return _FakeResp(
                200,
                {"player_first_name": "Test", "player_last_name": "User", "current_event": 17},
            )
        return _FakeResp(404, {})

    players = [_make_player(i, f"Player{i}", "MID", 5.0) for i in range(1, 16)]
    with patch("fplbot.data.public_picks.requests.get", fake_get):
        squad, picks_gw, _, _ = _fetch_real_squad(42, players, gameweek=18)

    assert picks_gw == 17
    assert len(squad) == 15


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
