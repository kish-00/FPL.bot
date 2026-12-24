"""Optimizer adapter (Day 7).

Thin, pure-function wrapper around the existing CBC MILP solver
(`fplbot.optimize.single_period.solve_single_period`). The solver is called
as-is and is never edited — the adapter only builds inputs and reads outputs.

Division of labour: the agent narrows (buy/sell shortlists); the solver
decides the provably optimal squad within that universe, including "no
change".
"""

from __future__ import annotations

from dataclasses import dataclass, field

from fplbot.core.models import OptimizationResult, Player
from fplbot.optimize.single_period import solve_single_period

# Sell price used when a player is transferred out (FPL sell ≈ current price).
SELL_PRICE_FIELD = "price"


@dataclass
class SquadView:
    """The agent's view of the current team state (inputs to the solver)."""

    squad: list[Player]          # current 15-man squad (with prices)
    bank: float                  # cash available (£m)
    free_transfers: int          # transfers available before a points hit
    price_map: dict[int, float]  # player_id -> current now_cost (£m)
    gameweek: int | None = None


@dataclass
class Candidates:
    """Agent-nominated shortlists (the agent narrows; the solver decides)."""

    buy: list[Player]   # players the transfer agent wants to consider buying
    sell: list[Player]  # current-squad players eligible to be sold (advisory)


@dataclass
class Transfer:
    player_out: Player
    player_in: Player
    cost_delta: float  # £m (price_in − price_out)


@dataclass
class Plan:
    """Adapter output: the optimal squad and the transfers to get there."""

    squad_15: list[Player]
    transfers: list[Transfer] = field(default_factory=list)
    hit_cost: int = 0            # points spent on extra transfers (−4 each)
    objective: float = 0.0       # solver's predicted value of the plan
    solver_status: str = ""
    solve_time_seconds: float = 0.0
    gameweek: int | None = None


def _effective_budget(view: SquadView) -> float:
    """Cash available for the new squad.

    Sales fund purchases, so the squad's sell value is treated as available
    cash — exactly as real FPL transfers work.
    """
    squad_value = sum(p.price for p in view.squad)
    return view.bank + squad_value


def _dedup(players: list[Player]) -> list[Player]:
    seen: set[int] = set()
    out: list[Player] = []
    for p in players:
        if p.id not in seen:
            seen.add(p.id)
            out.append(p)
    return out


def solve_week(view: SquadView, candidates: Candidates) -> Plan:
    """Solve for the optimal 15-man squad given the agent's shortlists.

    Player pool = current squad + buy candidates; effective budget =
    bank + squad sell value. The MILP picks the best 15 under formation,
    team-cap and budget constraints. Transfers out/in are derived by diffing
    the result against the current squad; hit_cost applies −4 per transfer
    beyond free_transfers.
    """
    pool = _dedup(list(view.squad) + list(candidates.buy))
    budget = _effective_budget(view)

    # solve_single_period fetches from the API only when players is None; we
    # pass a frozen pool, so this call makes no network requests.
    result: OptimizationResult = solve_single_period(
        players=pool,
        budget=budget,
        use_ml=False,
        solver="cbc",
    )

    chosen_ids = {p.id for p in result.squad}
    squad_ids = {p.id for p in view.squad}

    transfer_out_ids = sorted(squad_ids - chosen_ids)
    transfer_in_ids = sorted(chosen_ids - squad_ids)

    out_by_id = {p.id: p for p in view.squad}
    in_by_id = {p.id: p for p in result.squad}

    # Squad size is fixed at 15, so transfers-out and transfers-in always
    # match up one-for-one.
    transfers: list[Transfer] = []
    for out_id, in_id in zip(transfer_out_ids, transfer_in_ids, strict=True):
        out_player = out_by_id[out_id]
        in_player = in_by_id[in_id]
        cost_delta = in_player.price - out_player.price
        transfers.append(
            Transfer(
                player_out=out_player,
                player_in=in_player,
                cost_delta=cost_delta,
            )
        )

    n_out = len(transfer_out_ids)
    hit_cost = max(0, n_out - view.free_transfers) * 4

    return Plan(
        squad_15=list(result.squad),
        transfers=transfers,
        hit_cost=hit_cost,
        objective=result.total_expected_points,
        solver_status=result.solver_status,
        solve_time_seconds=result.solve_time_seconds,
        gameweek=view.gameweek or result.gameweek,
    )
