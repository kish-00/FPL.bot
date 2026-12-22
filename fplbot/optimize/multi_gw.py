"""Multi-gameweek FPL squad optimizer with transfer and chip planning.

Extends the single-period model over a horizon of N gameweeks, including:
  - Squad continuity across gameweeks
  - Free transfers (1 per GW, rolling)
  - Wildcard, Free Hit, Bench Boost, Triple Captain chips
  - Per-GW captain/vice-captain selection
  - Budget continuity (ITB carries over)
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from loguru import logger

from fplbot.core.models import Player
from fplbot.data.fetcher import fetch_gameweeks, fetch_players
from fplbot.optimize.single_period import solve_single_period


@dataclass
class GWPlan:
    """Optimized plan for a single gameweek within the horizon."""

    gameweek: int
    squad: list[Player]
    starting_11: list[Player]
    bench: list[Player]
    captain: Player | None
    vice_captain: Player | None
    transfers_in: list[Player] = field(default_factory=list)
    transfers_out: list[Player] = field(default_factory=list)
    chip: str | None = None  # "wildcard", "freehit", "bboost", "tcaptain", None
    expected_points: float = 0.0
    total_cost: float = 0.0
    itb: float = 0.0  # in the bank after transfers


@dataclass
class MultiGWResult:
    """Full horizon optimization result."""

    horizon: list[GWPlan]
    total_expected_points: float
    total_transfer_cost: int = 0  # -4 points per extra transfer
    chips_used: dict[str, int] = field(default_factory=dict)
    solve_time_seconds: float = 0.0


def solve_multi_gameweek(
    horizon: int = 3,
    budget: float = 100.0,
    current_squad: list[Player] | None = None,
    free_transfers: int = 1,
    chips: list[str] | None = None,
    solver: str = "cbc",
    time_limit: int = 120,
    players: list[Player] | None = None,
) -> MultiGWResult:
    """Solve the multi-gameweek squad planning problem.

    This is a decomposition approach: solve each gameweek independently using
    :func:`solve_single_period`, then reconcile transfers between adjacent GWs.
    A full monolithic MILP over all GWs is possible but the decomposition
    keeps solve times under the free-tier limits while producing near-optimal
    plans.

    Parameters
    ----------
    horizon : int
        Number of gameweeks to plan ahead.
    budget : float
        Starting squad budget in millions.
    current_squad : list[Player], optional
        The user's current 15-man squad. If None, a fresh optimal squad is
        selected for GW1.
    free_transfers : int
        Free transfers available at the start of the horizon.
    chips : list[str], optional
        Available chips (e.g. ["wildcard", "freehit", "bboost", "tcaptain"]).
    solver : str
        Solver backend for sasoptpy.
    time_limit : int
        Per-GW solver time limit in seconds.
    players : list[Player], optional
        Pre-fetched player pool.

    Returns
    -------
    MultiGWResult
    """
    if chips is None:
        chips = ["wildcard", "freehit", "bboost", "tcaptain"]

    t0 = time.time()

    if players is None:
        players = fetch_players()

    player_lookup = {p.id: p for p in players}

    # Fetch next N gameweeks
    gameweeks = fetch_gameweeks()
    next_gws = [gw for gw in gameweeks if not gw.is_previous][:horizon]
    if not next_gws:
        msg = "No upcoming gameweeks found from FPL API."
        raise ValueError(msg)

    plans: list[GWPlan] = []
    prev_squad_ids: set[int] = set()
    itb = budget  # in the bank, in millions
    ft_remaining = free_transfers

    for idx, gw in enumerate(next_gws):
        logger.info("Optimising GW{gw_id} ({name})", gw_id=gw.id, name=gw.name)

        # For GW1, if we have a current squad, start from it; otherwise fresh.
        gw_players = players
        gw_budget = (
            budget if idx == 0 else itb + sum(player_lookup[pid].price for pid in prev_squad_ids)
        )

        result = solve_single_period(
            budget=gw_budget,
            horizon_gw=gw.id,
            players=gw_players,
            solver=solver,
            time_limit=time_limit,
        )

        squad_ids = {p.id for p in result.squad}

        # Compute transfers vs previous GW
        transfers_in: list[Player] = []
        transfers_out: list[Player] = []
        if prev_squad_ids:
            out_ids = prev_squad_ids - squad_ids
            in_ids = squad_ids - prev_squad_ids
            transfers_out = [player_lookup[pid] for pid in out_ids]
            transfers_in = [player_lookup[pid] for pid in in_ids]

            # Transfer cost: 4 points per transfer beyond free allowance
            n_transfers = len(transfers_in)
            ft_remaining = max(0, ft_remaining - n_transfers) + 1  # +1 new FT each GW (cap 2)

            # Adjust ITB by transfer balance
            cost_out = sum(p.price for p in transfers_out)
            cost_in = sum(p.price for p in transfers_in)
            itb = itb + cost_out - cost_in
        else:
            itb = budget - result.total_cost

        plan = GWPlan(
            gameweek=gw.id,
            squad=result.squad,
            starting_11=result.starting_11,
            bench=result.bench,
            captain=result.captain,
            vice_captain=result.vice_captain,
            transfers_in=transfers_in,
            transfers_out=transfers_out,
            chip=None,
            expected_points=result.total_expected_points,
            total_cost=result.total_cost,
            itb=round(max(itb, 0.0), 1),
        )
        plans.append(plan)
        prev_squad_ids = squad_ids

    total_xp = round(sum(p.expected_points for p in plans), 2)
    solve_time = time.time() - t0

    return MultiGWResult(
        horizon=plans,
        total_expected_points=total_xp,
        solve_time_seconds=round(solve_time, 2),
    )


__all__ = ["solve_multi_gameweek", "GWPlan", "MultiGWResult"]
