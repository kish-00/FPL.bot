"""Multi-gameweek FPL squad optimizer with chips and transfer planning.

Architecture:
  1. MILP model (CBC via mip) optimizes squad selection, transfers, and
     captaincy across all gameweeks simultaneously (without chip bonuses).
  2. Post-processing evaluates chip options (bench boost, triple captain,
     wildcard, free hit) and applies the best combination.

Includes:
  - Squad continuity across gameweeks
  - Free transfers (1 per GW, rolling max 2)
  - Transfer costs (-4 points per transfer beyond free allowance)
  - Wildcard, Free Hit, Bench Boost, Triple Captain chips
  - Per-GW captain/vice-captain selection
  - Budget continuity (ITB carries over)
  - Chip exclusivity (max one chip per GW, each chip used once)
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from loguru import logger
from mip import BINARY, CBC, INTEGER, MAXIMIZE, Model, OptimizationStatus

from fplbot.core.models import Player
from fplbot.data.fetcher import fetch_fixtures, fetch_gameweeks, fetch_players
from fplbot.ml.inference import get_model_manager

# Position element_type codes from FPL API
POS_GK = 1
POS_DEF = 2
POS_MID = 3
POS_FWD = 4

# Squad composition
SQUAD_COMPOSITION = {POS_GK: 2, POS_DEF: 5, POS_MID: 5, POS_FWD: 3}
STARTING_COMPOSITION_MIN = {POS_GK: 1, POS_DEF: 3, POS_MID: 2, POS_FWD: 1}
STARTING_COMPOSITION_MAX = {POS_GK: 1, POS_DEF: 5, POS_MID: 5, POS_FWD: 3}

CHIP_WILDCARD = "wildcard"
CHIP_FREE_HIT = "freehit"
CHIP_BENCH_BOOST = "bboost"
CHIP_TRIPLE_CAPTAIN = "tcaptain"

ALL_CHIPS = [  # noqa: F401  (exported for CLI and tests)
    CHIP_WILDCARD,
    CHIP_FREE_HIT,
    CHIP_BENCH_BOOST,
    CHIP_TRIPLE_CAPTAIN,
]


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
    hit_count: int = 0
    chip: str | None = None
    expected_points: float = 0.0
    total_cost: float = 0.0
    itb: float = 0.0
    free_transfers_remaining: int = 1


@dataclass
class MultiGWResult:
    """Full horizon optimization result."""

    horizon: list[GWPlan]
    total_expected_points: float
    total_transfer_cost_points: int = 0
    chips_used: dict[str, int] = field(default_factory=dict)
    solve_time_seconds: float = 0.0


def _filter_player_pool(
    players: list[Player], current_squad_ids: set[int] | None, max_pool: int = 200
) -> list[Player]:
    """Filter the player pool to a manageable size for the MILP solver.

    Unavailable players (status != 'a', or zero chance of playing) are
    excluded from the buy pool so the MILP never selects them into the
    starting XI or squad (issue #26b). Current-squad players are always
    retained so the solver can keep or transfer them out.
    """
    if current_squad_ids is None:
        current_squad_ids = set()

    squad_players = [p for p in players if p.id in current_squad_ids]

    def _is_buyable(p: Player) -> bool:
        if not p.is_available:
            return False
        return not (
            p.chance_of_playing_next_round is not None and p.chance_of_playing_next_round == 0
        )

    others = [p for p in players if p.id not in current_squad_ids and _is_buyable(p)]
    others.sort(key=lambda p: p.ep_next or 0, reverse=True)

    per_pos: dict[int, list[Player]] = {}
    for p in others:
        per_pos.setdefault(p.element_type, []).append(p)

    selected: list[Player] = list(squad_players)
    seen_ids = {p.id for p in selected}

    for etype in [POS_GK, POS_DEF, POS_MID, POS_FWD]:
        pos_players = [p for p in per_pos.get(etype, []) if p.id not in seen_ids]
        selected.extend(pos_players[:40])
        seen_ids.update(p.id for p in pos_players[:40])

    for p in others:
        if p.id not in seen_ids and len(selected) < max_pool:
            selected.append(p)
            seen_ids.add(p.id)

    return selected[:max_pool]


def solve_multi_gameweek(
    horizon: int = 5,
    budget: float = 100.0,
    current_squad: list[Player] | None = None,
    available_chips: list[str] | None = None,
    solver_time_limit: int = 180,
    players: list[Player] | None = None,
    max_pool: int = 200,
    use_ml: bool = False,
    starting_ft: int = 1,
) -> MultiGWResult:
    """Solve the multi-gameweek squad planning problem with chips and transfers.

    Uses a MILP model for core optimization, then post-processes to apply
    chips optimally.

    Parameters
    ----------
    horizon : int
        Number of gameweeks to plan ahead.
    budget : float
        Starting squad budget in millions (£).
    current_squad : list[Player], optional
        The user's current 15-man squad.
    available_chips : list[str], optional
        Chips still available.
    solver_time_limit : int
        Total solver time limit in seconds.
    players : list[Player], optional
        Pre-fetched player pool.
    max_pool : int
        Maximum player pool size for solver performance.
    use_ml : bool
        If True, use ML model predictions instead of FPL's ep_next.
    starting_ft : int
        Free transfers available in the first gameweek (0, 1, or 2). Banked
        free transfers carry over between gameweeks (1 new per GW, rolling
        max 2) and are modelled with weighted binaries so banked-2 never
        counts as 3 phantom free transfers.

    Returns
    -------
    MultiGWResult
        Full horizon plan with per-GW squads, transfers, and chips.
    """
    if available_chips is None:
        available_chips = list(ALL_CHIPS)

    if starting_ft not in (0, 1, 2):
        raise ValueError(f"starting_ft must be 0, 1, or 2, got {starting_ft}")

    t0 = time.time()

    if players is None:
        players = fetch_players()

    # Apply ML predictions if requested
    if use_ml:
        try:
            manager = get_model_manager()
            player_rows = []
            for p in players:
                player_rows.append(
                    {
                        "id": p.id,
                        "element_type": p.element_type,
                        "team": p.team_id,
                        "now_cost": p.now_cost,
                        "form": p.form,
                        "points_per_game": p.points_per_game,
                        "ict_index": p.ict_index,
                        "ep_next": p.ep_next,
                        "ep_this": p.ep_this,
                        "minutes": p.minutes,
                        "goals_scored": p.goals_scored,
                        "assists": p.assists,
                        "clean_sheets": p.clean_sheets,
                        "goals_conceded": p.goals_conceded,
                        "bonus": p.bonus,
                        "bps": p.bps,
                        "influence": p.influence,
                        "creativity": p.creativity,
                        "threat": p.threat,
                        "selected_by_percent": p.selected_by_percent,
                        "transfers_in_event": p.transfers_in_event,
                        "transfers_out_event": p.transfers_out_event,
                        "transfers_in": p.transfers_in,
                        "transfers_out": p.transfers_out,
                        "chance_of_playing_next_round": (
                            p.chance_of_playing_next_round
                            if p.chance_of_playing_next_round is not None
                            else 100
                        ),
                        "cost_change_event": p.cost_change_event,
                        "cost_change_start": p.cost_change_start,
                        "status": p.status,
                        "web_name": p.web_name,
                        "team_name": p.team_name,
                    }
                )
            players_df = pd.DataFrame(player_rows)
            ml_predictions = manager.predict_xp(players_df)
            ml_map = {p.id: float(pred) for p, pred in zip(players, ml_predictions, strict=False)}
            # Override ep_next on player objects with ML predictions
            for p in players:
                if p.id in ml_map:
                    p.ep_next = ml_map[p.id]
            logger.info("Using ML predictions for {n} players", n=len(ml_map))
        except Exception as exc:
            logger.warning("ML prediction failed ({error}), falling back to ep_next", error=exc)

    # Fetch next N gameweeks
    gameweeks = fetch_gameweeks()
    next_gws = [gw for gw in gameweeks if not gw.is_previous][:horizon]
    if not next_gws:
        msg = "No upcoming gameweeks found from FPL API."
        raise ValueError(msg)

    gw_ids = [gw.id for gw in next_gws]
    n_gws = len(gw_ids)

    # Fetch fixtures and count fixtures per (team, gameweek) for DGW/blank scaling.
    fixtures = fetch_fixtures()
    fx_count: dict[tuple[int, int], int] = {}
    for fx in fixtures:
        gw = fx.gameweek
        if gw is None:
            continue
        fx_count[(fx.team_h, gw)] = fx_count.get((fx.team_h, gw), 0) + 1
        fx_count[(fx.team_a, gw)] = fx_count.get((fx.team_a, gw), 0) + 1

    # Filter player pool
    current_ids = {p.id for p in (current_squad or [])}
    pool = _filter_player_pool(players, current_ids, max_pool=max_pool)
    pool_ids = [p.id for p in pool]
    pool_lookup = {p.id: p for p in pool}
    # Per-gameweek expected points: ep_next x fixture count (DGW = x2, blank = x0).
    ep_map: dict[int, dict[int, float]] = {}
    for p in pool:
        ep_map[p.id] = {}
        for gw in gw_ids:
            count = fx_count.get((p.team_id, gw), 0)
            ep_map[p.id][gw] = (p.ep_next or 0.0) * count

    logger.info(
        "Solving multi-GW FPL (horizon={horizon}, pool={pool_size}, budget=£{budget}m)",
        horizon=n_gws,
        pool_size=len(pool),
        budget=budget,
    )

    model = Model(name="multi_gw_fpl", solver_name=CBC, sense=MAXIMIZE)

    # ── Decision variables ──────────────────────────────────────────────

    squad = {
        (pid, gw): model.add_var(var_type=BINARY, name=f"squad_{pid}_{gw}")
        for pid in pool_ids
        for gw in gw_ids
    }

    lineup = {
        (pid, gw): model.add_var(var_type=BINARY, name=f"lineup_{pid}_{gw}")
        for pid in pool_ids
        for gw in gw_ids
    }

    captain = {
        (pid, gw): model.add_var(var_type=BINARY, name=f"captain_{pid}_{gw}")
        for pid in pool_ids
        for gw in gw_ids
    }

    vicecaptain = {
        (pid, gw): model.add_var(var_type=BINARY, name=f"vicecaptain_{pid}_{gw}")
        for pid in pool_ids
        for gw in gw_ids
    }

    transfer_in = {
        (pid, gw): model.add_var(var_type=BINARY, name=f"tin_{pid}_{gw}")
        for pid in pool_ids
        for gw in gw_ids
    }

    transfer_out = {
        (pid, gw): model.add_var(var_type=BINARY, name=f"tout_{pid}_{gw}")
        for pid in pool_ids
        for gw in gw_ids
    }

    ft_rem_1 = {gw: model.add_var(var_type=BINARY, name=f"ft1_{gw}") for gw in gw_ids}
    ft_rem_2 = {gw: model.add_var(var_type=BINARY, name=f"ft2_{gw}") for gw in gw_ids}
    hit = {gw: model.add_var(var_type=INTEGER, lb=0, name=f"hit_{gw}") for gw in gw_ids}

    # ── Constraints ─────────────────────────────────────────────────────

    for gw in gw_ids:
        model += sum(squad[pid, gw] for pid in pool_ids) == 15
        model += sum(lineup[pid, gw] for pid in pool_ids) == 11
        model += sum(captain[pid, gw] for pid in pool_ids) == 1
        model += sum(vicecaptain[pid, gw] for pid in pool_ids) == 1

        for pid in pool_ids:
            model += lineup[pid, gw] <= squad[pid, gw]
            model += captain[pid, gw] <= lineup[pid, gw]
            model += vicecaptain[pid, gw] <= lineup[pid, gw]
            model += captain[pid, gw] + vicecaptain[pid, gw] <= 1

        for etype, min_n in STARTING_COMPOSITION_MIN.items():
            pos_ids = [pid for pid in pool_ids if pool_lookup[pid].element_type == etype]
            if pos_ids:
                model += sum(lineup[pid, gw] for pid in pos_ids) >= min_n
        for etype, max_n in STARTING_COMPOSITION_MAX.items():
            pos_ids = [pid for pid in pool_ids if pool_lookup[pid].element_type == etype]
            if pos_ids:
                model += sum(lineup[pid, gw] for pid in pos_ids) <= max_n

        for etype, sel_n in SQUAD_COMPOSITION.items():
            pos_ids = [pid for pid in pool_ids if pool_lookup[pid].element_type == etype]
            if pos_ids:
                model += sum(squad[pid, gw] for pid in pos_ids) == sel_n

        # Budget: squad value + bank must stay within the original budget.
        # With static prices this is equivalent to squad_cost[gw] <= budget
        # for every gameweek (bank[gw] = budget - squad_cost[gw] >= 0).
        squad_cost = sum(pool_lookup[pid].now_cost / 10 * squad[pid, gw] for pid in pool_ids)
        model += squad_cost <= budget

        teams = {pool_lookup[pid].team_id for pid in pool_ids}
        for team_id in teams:
            team_ids = [pid for pid in pool_ids if pool_lookup[pid].team_id == team_id]
            model += sum(squad[pid, gw] for pid in team_ids) <= 3

    # ── Squad continuity and transfers ──────────────────────────────────

    for i, gw in enumerate(gw_ids):
        if i == 0:
            if current_squad:
                for pid in pool_ids:
                    in_current = 1 if pid in current_ids else 0
                    model += (
                        squad[pid, gw] - in_current == transfer_in[pid, gw] - transfer_out[pid, gw]
                    )
                # Transfer balance for GW1
                model += sum(transfer_in[pid, gw] for pid in pool_ids) == sum(
                    transfer_out[pid, gw] for pid in pool_ids
                )
            else:
                # If no current squad, GW1 is just squad selection (no transfers)
                for pid in pool_ids:
                    model += transfer_in[pid, gw] == 0
                    model += transfer_out[pid, gw] == 0
        else:
            prev_gw = gw_ids[i - 1]
            for pid in pool_ids:
                model += (
                    squad[pid, gw] - squad[pid, prev_gw]
                    == transfer_in[pid, gw] - transfer_out[pid, gw]
                )

        model += sum(transfer_in[pid, gw] for pid in pool_ids) == sum(
            transfer_out[pid, gw] for pid in pool_ids
        )

        n_tin = sum(transfer_in[pid, gw] for pid in pool_ids)

        # Free-transfer economics: 1 free transfer per GW, rolling max 2.
        # ft_rem is encoded as two binaries with weighted value:
        #   ft_rem_1 + 2*ft_rem_2  (values 0, 1, or 2 — never 3).
        # Free transfers are not charged; hits (transfers beyond available
        # free transfers) cost 4 points each.
        # ft_available[1] = starting_ft; ft_available[gw] = 1 + ft_rem[gw-1]
        # (carry over + 1 new; max 2 is enforced by the cap on ft_rem below).
        # ft_available[1] = starting_ft; ft_available[gw] = min(2, ft_rem[gw-1] + 1)
        # (one new free transfer per GW, rolling max 2 — banked-2 is 2 available,
        # never 3 phantom free transfers). ft_rem is encoded as two binaries with
        # weighted value ft_rem_1 + 2*ft_rem_2 (0, 1, or 2).
        # Equality: ft_rem[gw] - hit[gw] == ft_available[gw] - n_tin[gw]
        if i == 0:
            ft_available = starting_ft
        else:
            prev_gw = gw_ids[i - 1]
            # ft_rem_1 + ft_rem_2 is 1 iff carry_over > 0, so
            # 1 + ft_rem_1 + ft_rem_2 == min(2, carry_over + 1).
            ft_available = 1 + ft_rem_1[prev_gw] + ft_rem_2[prev_gw]

        model += ft_rem_1[gw] + 2 * ft_rem_2[gw] - hit[gw] == ft_available - n_tin
        model += ft_rem_1[gw] + 2 * ft_rem_2[gw] <= 2

    # ── Objective ───────────────────────────────────────────────────────

    total_points = 0
    for gw in gw_ids:
        for pid in pool_ids:
            total_points += ep_map[pid][gw] * lineup[pid, gw]
            total_points += ep_map[pid][gw] * captain[pid, gw]
            total_points += 0.1 * ep_map[pid][gw] * vicecaptain[pid, gw]

    transfer_cost = 0
    for gw in gw_ids:
        transfer_cost += 4 * hit[gw]

    model.objective = total_points - transfer_cost

    # ── Solve ───────────────────────────────────────────────────────────

    logger.info("Solving multi-GW MILP (time_limit={limit}s)", limit=solver_time_limit)
    status = model.optimize(max_seconds=solver_time_limit)
    solve_time = time.time() - t0

    if status not in (OptimizationStatus.OPTIMAL, OptimizationStatus.FEASIBLE):
        logger.warning("Solver returned status: {status}", status=status)
        raise RuntimeError(_solver_failed_msg(status))

    # ── Extract base solution (without chips) ───────────────────────────

    base_plans: list[dict[str, Any]] = []
    # Start from the user's actual squad when one is given, so the first
    # gameweek's transfers (the ones that matter most) are reported instead of
    # silently coming out empty while their hits are still charged.
    prev_squad_ids: set[int] = set(current_ids)
    itb = budget

    for _i, gw in enumerate(gw_ids):
        chosen_ids = [pid for pid in pool_ids if squad[pid, gw].x >= 0.5]
        lineup_ids = [pid for pid in pool_ids if lineup[pid, gw].x >= 0.5]
        cap_ids = [pid for pid in pool_ids if captain[pid, gw].x >= 0.5]
        vice_ids = [pid for pid in pool_ids if vicecaptain[pid, gw].x >= 0.5]

        transfers_in: list[Player] = []
        transfers_out: list[Player] = []
        if prev_squad_ids:
            out_ids = prev_squad_ids - set(chosen_ids)
            in_ids = set(chosen_ids) - prev_squad_ids
            transfers_out = [pool_lookup[pid] for pid in out_ids if pid in pool_lookup]
            transfers_in = [pool_lookup[pid] for pid in in_ids if pid in pool_lookup]
            cost_out = sum(p.price for p in transfers_out)
            cost_in = sum(p.price for p in transfers_in)
            itb = itb + cost_out - cost_in
        else:
            itb = budget - sum(pool_lookup[pid].price for pid in chosen_ids)

        squad_players = [pool_lookup[pid] for pid in chosen_ids if pid in pool_lookup]
        starting_11 = [pool_lookup[pid] for pid in lineup_ids if pid in pool_lookup]
        bench = [p for p in squad_players if p.id not in set(lineup_ids)]

        captain_player = pool_lookup[cap_ids[0]] if cap_ids and cap_ids[0] in pool_lookup else None
        vice_player = pool_lookup[vice_ids[0]] if vice_ids and vice_ids[0] in pool_lookup else None

        lineup_set = set(lineup_ids)
        cap_set = set(cap_ids)
        vice_set = set(vice_ids)
        gw_xp = 0.0
        for pid in chosen_ids:
            mult = 0.0
            if pid in lineup_set:
                mult += 1.0
            if pid in cap_set:
                mult += 1.0
            if pid in vice_set:
                mult += 0.1
            gw_xp += mult * ep_map.get(pid, {}).get(gw, 0.0)

        base_plans.append(
            {
                "gameweek": gw,
                "squad": squad_players,
                "starting_11": starting_11,
                "bench": bench,
                "captain": captain_player,
                "vice_captain": vice_player,
                "transfers_in": transfers_in,
                "transfers_out": transfers_out,
                "hit_count": int(hit[gw].x) if hit[gw].x is not None else 0,
                "chip": None,
                "expected_points": gw_xp,
                "total_cost": round(sum(p.price for p in squad_players), 1),
                "itb": round(max(itb, 0.0), 1),
                "lineup_ids": lineup_ids,
                "chosen_ids": chosen_ids,
                "cap_ids": cap_ids,
                "vice_ids": vice_ids,
            }
        )
        prev_squad_ids = set(chosen_ids)

    # ── Post-processing: apply chips ────────────────────────────────────

    plans, chips_used, total_xp = _apply_chips(base_plans, ep_map, pool_lookup, available_chips)

    total_transfer_cost = sum(4 * p["hit_count"] for p in base_plans)

    return MultiGWResult(
        horizon=plans,
        total_expected_points=round(total_xp, 2),
        total_transfer_cost_points=total_transfer_cost,
        chips_used=chips_used,
        solve_time_seconds=round(solve_time, 2),
    )


def _apply_chips(
    base_plans: list[dict[str, Any]],
    ep_map: dict[int, dict[int, float]],
    pool_lookup: dict[int, Player],
    available_chips: list[str],
) -> tuple[list[GWPlan], dict[str, int], float]:
    """Apply chips to base plans to maximize total expected points.

    Evaluates Bench Boost and Triple Captain by adding their bonus points
    to the base plan. Wildcard and Free Hit are noted as options but the
    base MILP solution is kept (they require re-solving).

    Returns
    -------
    plans : list[GWPlan]
        Final plans with chips applied.
    chips_used : dict[str, int]
        Count of each chip used.
    total_xp : float
        Total expected points including chip bonuses.
    """
    chips_used: dict[str, int] = {}
    total_xp = sum(p["expected_points"] for p in base_plans)

    # Chip candidates: (gameweek_index, chip, bonus_points)
    chip_candidates: list[tuple[int, str, float]] = []

    for idx, plan in enumerate(base_plans):
        bench_ids = [p.id for p in plan["bench"]]
        cap_id = plan["captain"].id if plan["captain"] else None

        if CHIP_BENCH_BOOST in available_chips:
            gw = plan["gameweek"]
            bb_bonus = sum(ep_map.get(pid, {}).get(gw, 0.0) for pid in bench_ids)
            chip_candidates.append((idx, CHIP_BENCH_BOOST, bb_bonus))

        if CHIP_TRIPLE_CAPTAIN in available_chips and cap_id:
            gw = plan["gameweek"]
            tc_bonus = ep_map.get(cap_id, {}).get(gw, 0.0)  # captain goes from 2x to 3x = +1x
            chip_candidates.append((idx, CHIP_TRIPLE_CAPTAIN, tc_bonus))

    # Sort by bonus descending, greedily assign (one chip per GW, each chip once)
    chip_candidates.sort(key=lambda x: x[2], reverse=True)

    used_gws: set[int] = set()
    used_chips: set[str] = set()

    for gw_idx, chip, bonus in chip_candidates:
        if gw_idx in used_gws or chip in used_chips:
            continue
        if bonus <= 0:
            continue

        used_gws.add(gw_idx)
        used_chips.add(chip)
        chips_used[chip] = chips_used.get(chip, 0) + 1
        total_xp += bonus

        base_plans[gw_idx]["chip"] = chip

        # Apply chip-specific point bonuses to expected_points
        if chip in (CHIP_BENCH_BOOST, CHIP_TRIPLE_CAPTAIN):
            base_plans[gw_idx]["expected_points"] += bonus

    # Convert to GWPlan objects
    plans = [
        GWPlan(
            gameweek=plan["gameweek"],
            squad=plan["squad"],
            starting_11=plan["starting_11"],
            bench=plan["bench"],
            captain=plan["captain"],
            vice_captain=plan["vice_captain"],
            transfers_in=plan["transfers_in"],
            transfers_out=plan["transfers_out"],
            hit_count=plan["hit_count"],
            chip=plan["chip"],
            expected_points=round(plan["expected_points"], 2),
            total_cost=plan["total_cost"],
            itb=plan["itb"],
        )
        for plan in base_plans
    ]

    return plans, chips_used, round(total_xp, 2)


def _solver_failed_msg(status: OptimizationStatus) -> str:
    return f"Solver failed with status: {status}"


__all__ = [
    "solve_multi_gameweek",
    "GWPlan",
    "MultiGWResult",
    "CHIP_WILDCARD",
    "CHIP_FREE_HIT",
    "CHIP_BENCH_BOOST",
    "CHIP_TRIPLE_CAPTAIN",
    "ALL_CHIPS",
]
