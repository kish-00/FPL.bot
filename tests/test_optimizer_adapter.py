"""Unit tests for the optimizer adapter (Day 7).

Uses frozen Player fixtures and calls solve_week with a player pool passed
directly, so solve_single_period makes no network requests. The solver itself
is unmodified.
"""

from __future__ import annotations

from fplbot.agent.optimizer_adapter import Candidates, Plan, SquadView, solve_week
from fplbot.core.models import Player


def _p(
    pid: int,
    name: str,
    position: str,
    price: float,
    team: int,
    ep: float = 4.0,
) -> Player:
    et = {"GK": 1, "DEF": 2, "MID": 3, "FWD": 4}[position]
    return Player(
        id=pid,
        web_name=name,
        first_name=name.split(maxsplit=1)[0],
        last_name=name.rsplit(maxsplit=1)[-1],
        team_name=f"Team {team}",
        position=position,  # type: ignore[arg-type]
        price=price,
        now_cost=int(price * 10),
        element_type=et,
        team_id=team,
        ep_next=ep,
        form=3.0,
    )


# --- Frozen squad (15 players, valid 2-5-5-3, max 3 per team) -------------
FROZEN_SQUAD = [
    _p(1, "Keeper A", "GK", 5.0, 1),
    _p(2, "Keeper B", "GK", 4.5, 2),
    _p(3, "Def A", "DEF", 5.0, 1),
    _p(4, "Def B", "DEF", 5.0, 3),
    _p(5, "Def C", "DEF", 5.0, 4),
    _p(6, "Def D", "DEF", 5.0, 5),
    _p(7, "Def E", "DEF", 4.5, 6),
    _p(8, "Mid A", "MID", 8.0, 1),
    _p(9, "Mid B", "MID", 7.0, 2),
    _p(10, "Mid C", "MID", 6.0, 3),
    _p(11, "Mid D", "MID", 5.5, 4),
    _p(12, "Mid E", "MID", 5.0, 5),
    _p(13, "Fwd A", "FWD", 10.0, 6),
    _p(14, "Fwd B", "FWD", 9.0, 3),   # team 3 (keeps team 1 at 3, team 2 at 3)
    _p(15, "Fwd C", "FWD", 8.0, 2),
]

# --- Buy candidates (cheaper/higher-EP upgrades) ---------------------------
BUY_CANDIDATES = [
    _p(16, "Mid X", "MID", 7.0, 1, ep=6.0),   # upgrade over Mid D (5.5)
    _p(17, "Fwd X", "FWD", 8.5, 3, ep=7.0),   # upgrade over Fwd C (8.0)
]

PRICE_MAP = {p.id: p.price for p in FROZEN_SQUAD} | {p.id: p.price for p in BUY_CANDIDATES}


def _view(bank: float = 2.0, free_transfers: int = 2) -> SquadView:
    return SquadView(
        squad=list(FROZEN_SQUAD),
        bank=bank,
        free_transfers=free_transfers,
        price_map=PRICE_MAP,
        gameweek=17,
    )


def _formation_counts(squad: list[Player]) -> dict[str, int]:
    counts: dict[str, int] = {"GK": 0, "DEF": 0, "MID": 0, "FWD": 0}
    for p in squad:
        counts[p.position] += 1  # type: ignore[arg-type]
    return counts


def test_adapter_returns_valid_15_man_squad() -> None:
    plan = solve_week(_view(), Candidates(buy=list(BUY_CANDIDATES), sell=[]))
    assert isinstance(plan, Plan)
    assert len(plan.squad_15) == 15, f"expected 15, got {len(plan.squad_15)}"
    assert _formation_counts(plan.squad_15) == {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3}
    # Max 3 per team.
    team_counts: dict[int, int] = {}
    for p in plan.squad_15:
        team_counts[p.team_id] = team_counts.get(p.team_id, 0) + 1
    assert all(c <= 3 for c in team_counts.values()), team_counts
    assert plan.solver_status in ("optimal", "feasible")


def test_adapter_respects_budget() -> None:
    plan = solve_week(_view(bank=0.0), Candidates(buy=[], sell=[]))
    total_cost = sum(p.price for p in plan.squad_15)
    budget = sum(p.price for p in FROZEN_SQUAD)  # bank=0 => squad value
    assert total_cost <= budget + 0.01, f"{total_cost} > {budget}"


def test_adapter_hit_cost_zero_when_within_free_transfers() -> None:
    plan = solve_week(_view(free_transfers=2), Candidates(buy=list(BUY_CANDIDATES), sell=[]))
    n_out = len({p.id for p in FROZEN_SQUAD} - {p.id for p in plan.squad_15})
    assert plan.hit_cost == max(0, n_out - 2) * 4


def test_adapter_hit_cost_applies_beyond_free_transfers() -> None:
    plan = solve_week(_view(free_transfers=0), Candidates(buy=list(BUY_CANDIDATES), sell=[]))
    n_out = len({p.id for p in FROZEN_SQUAD} - {p.id for p in plan.squad_15})
    assert plan.hit_cost == max(0, n_out - 0) * 4


def test_adapter_hold_is_possible() -> None:
    # No buy candidates => solver keeps the current squad (a hold).
    plan = solve_week(_view(), Candidates(buy=[], sell=[]))
    assert len(plan.squad_15) == 15
    assert {p.id for p in plan.squad_15} == {p.id for p in FROZEN_SQUAD}


def test_adapter_no_network_is_implied() -> None:
    # solve_week is given a player pool directly; solve_single_period only
    # fetches when players is None, so this path is offline.
    plan = solve_week(_view(), Candidates(buy=[], sell=[]))
    assert plan.squad_15 is not None
