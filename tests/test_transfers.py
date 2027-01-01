"""Tests for the transfer recommendation engine."""

from __future__ import annotations

from fplbot.core.models import Player
from fplbot.transfers import get_transfer_summary, recommend_transfers


def _make_players(n_per_pos: int = 8) -> list[Player]:
    """Generate a synthetic player pool."""
    players: list[Player] = []
    pid = 1
    for pos, etype in [("GK", 1), ("DEF", 2), ("MID", 3), ("FWD", 4)]:
        for i in range(n_per_pos):
            players.append(
                Player(
                    id=pid,
                    web_name=f"{pos}{i}",
                    first_name=pos,
                    last_name=str(i),
                    team_name=f"Team{i % 8}",
                    position=pos,  # type: ignore[arg-type]
                    price=4.5 + (i * 0.5),
                    now_cost=int((4.5 + i * 0.5) * 10),
                    element_type=etype,
                    team_id=i % 8,
                    ep_next=2.0 + (i * 0.3),
                    form=3.0,
                    selected_by_percent=10.0,
                )
            )
            pid += 1
    return players


def test_recommend_transfers_returns_valid_plan() -> None:
    players = _make_players()
    # Use a valid 15-man squad as current
    current_squad = players[:15]

    result = recommend_transfers(
        current_squad=current_squad,
        horizon=2,
        budget=100.0,
        players=players,
        max_transfers=2,
    )

    assert result.total_expected_points > 0
    assert result.total_transfer_cost >= 0
    assert len(result.squad_after) == 15


def test_recommend_transfers_structure() -> None:
    players = _make_players()
    current_squad = players[:15]

    result = recommend_transfers(
        current_squad=current_squad,
        horizon=3,
        budget=100.0,
        players=players,
        max_transfers=1,
    )

    for rec in result.recommendations:
        assert rec.player_out is not None
        assert rec.player_in is not None
        assert rec.gameweek > 0
        assert isinstance(rec.reason, str)
        assert isinstance(rec.expected_point_gain, float)


def test_recommend_transfers_with_ml() -> None:
    players = _make_players()
    current_squad = players[:15]

    result = recommend_transfers(
        current_squad=current_squad,
        horizon=2,
        budget=100.0,
        players=players,
        use_ml=False,
        max_transfers=1,
    )

    assert result.total_expected_points > 0


def test_get_transfer_summary() -> None:
    players = _make_players()
    current_squad = players[:15]

    result = recommend_transfers(
        current_squad=current_squad,
        horizon=2,
        budget=100.0,
        players=players,
        max_transfers=1,
    )

    summary = get_transfer_summary(result)
    assert "Total expected points" in summary
    assert "Transfer cost" in summary


def test_recommend_transfers_passes_free_transfers_to_the_solver(monkeypatch) -> None:
    """``free_transfers`` is not dead plumbing: it reaches the solver as ``starting_ft``.

    Before this, no caller could pass the user's real free-transfer count into
    the multi-GW model, so banked transfers were always assumed to be 1.
    """
    from fplbot import transfers as transfers_mod
    from fplbot.optimize.multi_gw import MultiGWResult

    players = _make_players()
    captured: dict = {}

    def fake_solve(**kwargs):
        captured.update(kwargs)
        return MultiGWResult(horizon=[], total_expected_points=0.0)

    monkeypatch.setattr(transfers_mod, "solve_multi_gameweek", fake_solve)
    transfers_mod.recommend_transfers(
        players[:15], horizon=1, budget=100.0, players=players, available_chips=[], free_transfers=2
    )
    assert captured["starting_ft"] == 2

    transfers_mod.recommend_transfers(
        players[:15], horizon=1, budget=100.0, players=players, available_chips=[]
    )
    assert captured["starting_ft"] == 1, "default is one free transfer"
