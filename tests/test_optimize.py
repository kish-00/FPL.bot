"""Tests for the optimization engine."""

from __future__ import annotations

from collections import Counter

from fplbot.core.models import Player
from fplbot.optimize.single_period import solve_single_period


def _make_players(n_per_pos: int = 6) -> list[Player]:
    """Generate a synthetic player pool large enough for a valid 15-man squad."""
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
                    team_name=f"Team{i % 10}",
                    position=pos,  # type: ignore[arg-type]
                    price=4.5 + (i * 0.5),
                    now_cost=int((4.5 + i * 0.5) * 10),
                    element_type=etype,
                    team_id=i % 10,
                    ep_next=2.0 + (i * 0.3),
                    form=3.0,
                    selected_by_percent=10.0,
                )
            )
            pid += 1
    return players


def test_solve_single_period_returns_valid_squad() -> None:
    players = _make_players()
    result = solve_single_period(budget=100.0, players=players, solver="cbc")

    assert len(result.squad) == 15
    assert len(result.starting_11) == 11
    assert len(result.bench) == 4
    assert result.captain is not None
    assert result.vice_captain is not None
    assert result.captain.id in {p.id for p in result.starting_11}
    assert result.vice_captain.id in {p.id for p in result.starting_11}
    assert result.total_expected_points > 0
    assert result.total_cost <= 100.0


def test_solve_single_period_respects_budget() -> None:
    players = _make_players()
    result = solve_single_period(budget=100.0, players=players, solver="cbc")
    assert result.total_cost <= 100.0


def test_solve_single_period_infeasible_budget_raises() -> None:
    players = _make_players()
    # Minimum valid squad cost with this data is ~£69m, so £20m is infeasible
    msg = "Expected RuntimeError for infeasible budget"
    try:
        solve_single_period(budget=20.0, players=players, solver="cbc")
        raise AssertionError(msg)
    except RuntimeError:
        pass  # expected


def test_solve_single_period_position_counts() -> None:
    players = _make_players()
    result = solve_single_period(budget=100.0, players=players, solver="cbc")

    squad_counts = Counter(p.position for p in result.squad)  # type: ignore[arg-type]
    assert squad_counts["GK"] == 2
    assert squad_counts["DEF"] == 5
    assert squad_counts["MID"] == 5
    assert squad_counts["FWD"] == 3
