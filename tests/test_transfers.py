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


def test_recommend_transfers_rolls_free_transfers_forward(monkeypatch):
    """Extraction carries free transfers forward like the solver: FT=2 spent in GW1
    leaves one free transfer in GW2 (carryover 0 + new grant), then hits apply.

    The recommendation layer only surfaces positive-net moves, so it never has
    to equal the solver's raw hit count — but the hit it *does* charge must
    follow the rolling allowance, not re-grant the starting count each GW.
    """
    from fplbot import transfers as transfers_mod
    from fplbot.optimize.multi_gw import GWPlan, MultiGWResult

    etype = {"GK": 1, "DEF": 2, "MID": 3, "FWD": 4}

    def mk(pid, name, pos, price, ep):
        return Player(
            id=pid,
            web_name=name,
            first_name=name,
            last_name="x",
            team_name="T",
            position=pos,
            price=price,
            now_cost=int(price * 10),
            element_type=etype[pos],
            team_id=0,
            ep_next=ep,
            form=0.0,
            selected_by_percent=0.0,
        )

    squad = [
        mk(1, "GK1", "GK", 4.5, 1.0),
        mk(2, "GK2", "GK", 4.5, 1.0),
        mk(3, "D1", "DEF", 4.5, 1.0),
        mk(4, "D2", "DEF", 4.5, 1.0),
        mk(5, "D3", "DEF", 4.5, 1.0),
        mk(6, "D4", "DEF", 4.5, 1.0),
        mk(7, "D5", "DEF", 4.5, 1.0),
        mk(8, "M1", "MID", 4.5, 1.0),
        mk(9, "M2", "MID", 4.5, 1.0),
        mk(10, "M3", "MID", 4.5, 1.0),
        mk(11, "M4", "MID", 4.5, 1.0),
        mk(12, "M5", "MID", 4.5, 1.0),
        mk(13, "F1", "FWD", 4.5, 1.0),
        mk(14, "F2", "FWD", 4.5, 1.0),
        mk(15, "F3", "FWD", 4.5, 1.0),
    ]
    market = [
        mk(16, "U2", "DEF", 5.0, 7.0),
        mk(17, "V2", "DEF", 5.0, 7.0),
        mk(18, "U3", "MID", 5.0, 7.0),
        mk(19, "U4", "FWD", 7.0, 7.0),
    ]
    players = squad + market

    def gw_plan(gw, squad_ids, transfers_in):
        return GWPlan(
            gameweek=gw,
            squad=[p for p in players if p.id in squad_ids],
            starting_11=[],
            bench=[],
            captain=None,
            vice_captain=None,
            transfers_in=transfers_in,
            transfers_out=[],
            hit_count=0,
        )

    captured: dict = {}

    def fake_solve(**kwargs):
        captured.update(kwargs)
        return MultiGWResult(
            horizon=[
                gw_plan(
                    18,
                    {1, 2, 16, 17, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15},
                    [players[15], players[16]],
                ),  # D1->U2, D2->V2, both free with FT=2
                gw_plan(
                    19, {1, 2, 16, 17, 5, 6, 7, 18, 9, 10, 11, 12, 19}, [players[17], players[18]]
                ),  # M1->U3 free via carryover, F1->U4 paid
                gw_plan(20, {1, 2, 16, 17, 5, 6, 7, 18, 9, 10, 11, 12, 19}, []),
            ],
            total_expected_points=0.0,
        )

    monkeypatch.setattr(transfers_mod, "solve_multi_gameweek", fake_solve)

    rec = transfers_mod.recommend_transfers(
        squad,
        horizon=3,
        budget=100.0,
        players=players,
        available_chips=[],
        free_transfers=2,
        max_transfers=5,
    )
    gw1 = [r for r in rec.recommendations if r.gameweek == 18]
    gw2 = [r for r in rec.recommendations if r.gameweek == 19]

    assert len(gw1) == 2
    assert all(r.transfer_cost == 0 for r in gw1), "GW1: both moves free with FT=2"
    assert len(gw2) == 2
    assert gw2[0].transfer_cost == 0, "GW2: first move free (banked carryover + new grant)"
    assert gw2[1].transfer_cost == 4, "GW2: second move paid (rolling allowance exhausted)"
    assert captured["starting_ft"] == 2
