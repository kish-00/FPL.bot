"""Tests for fplbot.data.public_picks: real squad resolution from public endpoints.

Covers the remediation findings:
  * free transfers derived from history minus pending transfers already replayed
    (a pre-deadline move isn't advised as a second "free" transfer)
  * bank/history failure raises loudly (no imaginary £100m bank)
  * a replayed squad that isn't exactly 15 raises (no illegal downstream plans)
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from fplbot.core.models import Player
from fplbot.data.public_picks import fetch_real_squad_state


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


def _full_squad() -> list[Player]:
    return [_make_player(i, f"Player{i}", "MID", 5.0) for i in range(1, 16)]


def _fake_get(*, picks_18, picks_17, transfers, history, entry):
    """Build a requests.get fake keyed by URL substring."""

    def fake_get(url: str, **kwargs):  # noqa: ARG001
        if "/event/18/picks/" in url:
            return _Resp(200, picks_18)
        if "/event/17/picks/" in url:
            return _Resp(200, picks_17)
        if "/transfers/" in url:
            return _Resp(200, transfers)
        if "/history/" in url:
            return _Resp(200, history)
        if url.rstrip("/") == "https://fantasy.premierleague.com/api/entry/42":
            return _Resp(200, entry)
        return _Resp(404, {})

    return fake_get


class _Resp:
    def __init__(self, status_code: int, json_data):
        self.status_code = status_code
        self._json = json_data

    def json(self):
        return self._json or {}


def test_pending_transfer_consumes_free_transfer():
    """Replayed pending transfer-in reduces derived free transfers 1-for-1."""
    squad = _full_squad() + [_make_player(100, "Player100", "MID", 5.0)]
    with patch(
        "fplbot.data.public_picks.requests.get",
        _fake_get(
            picks_18={"picks": []},  # target GW has no picks -> fallback replays transfers
            picks_17={"picks": [{"element": i} for i in range(1, 16)]},
            transfers=[{"event": 18, "element_in": 100, "element_out": 1}],
            history={"current": [{"event": 18, "bank": 120, "event_transfers": 0}]},
            entry={"current_event": 17},
        ),
    ):
        resolved, picks_gw, bank, free_transfers = fetch_real_squad_state(squad, 42, 18)
    assert picks_gw == 17  # fallback: GW18 has no picks -> current event 17
    assert bank == 12.0  # 120 tenths = £12.0m
    # 1 free per GW minus the replayed event-18 transfer = 0.
    assert free_transfers == 0, f"expected 0 FT after replay, got {free_transfers}"
    ids = {p.id for p in resolved}
    assert 1 not in ids
    assert 100 in ids


def test_pending_transfer_floor_is_zero():
    """free_transfers never goes negative when pending moves exceed the floor."""
    squad = _full_squad() + [
        _make_player(100, "Player100", "MID", 5.0),
        _make_player(101, "Player101", "MID", 5.0),
    ]
    with patch(
        "fplbot.data.public_picks.requests.get",
        _fake_get(
            picks_18={"picks": []},  # target GW has no picks -> fallback replays transfers
            picks_17={"picks": [{"element": i} for i in range(1, 16)]},
            transfers=[
                {"event": 18, "element_in": 100, "element_out": 1},
                {"event": 18, "element_in": 101, "element_out": 2},
            ],
            history={"current": [{"event": 18, "bank": 120, "event_transfers": 0}]},
            entry={"current_event": 17},
        ),
    ):
        resolved, picks_gw, bank, free_transfers = fetch_real_squad_state(squad, 42, 18)
    assert free_transfers == 0  # floored at 0, not -1


def test_missing_bank_history_raises_loudly():
    """No entry history / bank must raise rather than fabricate £100m."""
    squad = _full_squad()
    with (
        patch(
            "fplbot.data.public_picks.requests.get",
            _fake_get(
                picks_18={"picks": [{"element": i} for i in range(1, 16)]},
                picks_17=None,
                transfers=[],
                history={"current": []},  # no bank
                entry={"current_event": 17},
            ),
        ),
        pytest.raises(RuntimeError, match="Cannot resolve bank"),
    ):
        fetch_real_squad_state(squad, 42, 18)


def test_unavailable_entry_history_raises_loudly():
    """A failing history endpoint raises (no silent fallback to imaginary bank)."""

    def failing_get(url: str, **kwargs):  # noqa: ARG001
        if "/event/18/picks/" in url:
            return _Resp(200, {"picks": [{"element": i} for i in range(1, 16)]})
        raise RuntimeError("network down")

    squad = _full_squad()
    with (
        patch("fplbot.data.public_picks.requests.get", failing_get),
        pytest.raises(RuntimeError, match="Cannot resolve bank"),
    ):
        fetch_real_squad_state(squad, 42, 18)


def test_replayed_squad_not_fifteen_raises():
    """Replay that drops a player without adding a replacement (< 15) raises."""
    # picks_17 has only 14 resolvable players (player 15 missing from bootstrap)
    squad = _full_squad()[:14]
    with (
        patch(
            "fplbot.data.public_picks.requests.get",
            _fake_get(
                picks_18=None,  # target GW no picks -> fallback to GW17
                picks_17={"picks": [{"element": i} for i in range(1, 15)]},
                transfers=[],
                history={"current": [{"event": 18, "bank": 120, "event_transfers": 0}]},
                entry={"current_event": 17},
            ),
        ),
        pytest.raises(RuntimeError, match="expected 15"),
    ):
        fetch_real_squad_state(squad, 42, 18)
