"""Single-gameweek FPL squad optimization using the `mip` package (CBC solver).

This is a refactor of the original `notebooks/single_period.ipynb` into
a clean, testable module. Uses `mip` (which bundles CBC via cbcbox) instead of
sasoptpy + MPS files, since sasoptpy's `model.solve()` requires a commercial
SAS CAS session and CBC's MPS file interface doesn't reliably write back
variable values.
"""

from __future__ import annotations

import time

import pandas as pd
from loguru import logger
from mip import BINARY, CBC, MAXIMIZE, Model, OptimizationStatus

from fplbot.config import settings
from fplbot.core.models import OptimizationResult, Player
from fplbot.data.fetcher import fetch_players
from fplbot.ml.inference import get_model_manager


def _build_merged_dataframe(players: list[Player]) -> pd.DataFrame:
    """Convert a list of Player models into a DataFrame for the solver."""
    rows = []
    for p in players:
        rows.append(
            {
                "id": p.id,
                "name": p.web_name,
                "element_type": p.element_type,
                "team": p.team_name,
                "now_cost": p.now_cost,
                "position": p.position,
                "price": p.price,
                "ep_next": p.ep_next,
                "form": p.form,
                "points_per_game": p.points_per_game,
                "selected_by_percent": p.selected_by_percent,
            }
        )
    df = pd.DataFrame(rows)
    df = df.set_index("id")
    return df


def solve_single_period(
    budget: float | None = None,
    horizon_gw: int | None = None,
    players: list[Player] | None = None,
    solver: str = "cbc",
    time_limit: int | None = None,
    use_ml: bool = False,
) -> OptimizationResult:
    """Solve the single-gameweek squad selection problem.

    Maximises expected points for the next gameweek subject to:
      - 15-player squad (2 GK, 5 DEF, 5 MID, 3 FWD)
      - 11-player starting lineup with valid formation
      - 1 captain, 1 vice-captain (both in starting XI)
      - Max 3 players from any single team
      - Budget limit (default £100.0m)

    Parameters
    ----------
    budget : float, optional
        Squad budget in millions. Defaults to settings.default_budget.
    horizon_gw : int, optional
        Gameweek to optimise for.
    players : list[Player], optional
        Pre-fetched player list. If None, fetched from the FPL API.
    solver : str
        Solver name (only "cbc" supported).
    time_limit : int, optional
        Solver time limit in seconds.
    use_ml : bool
        If True, use ML model predictions instead of FPL's ep_next.

    Returns
    -------
    OptimizationResult
        The optimal squad, captain, vice-captain, and expected points.
    """
    budget = budget or settings.default_budget
    time_limit = time_limit or settings.solver_time_limit

    if players is None:
        players = fetch_players()

    merged = _build_merged_dataframe(players)

    # Use ML predictions or FPL's ep_next as per-player expected-points proxy.
    target_col = "ep_next"
    if use_ml:
        try:
            manager = get_model_manager()
            # Build DataFrame for ML inference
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
            # Override ep_next in merged with ML predictions
            for pid in merged.index:
                if pid in ml_map:
                    merged.loc[pid, "ep_next"] = ml_map[pid]
            target_col = "ep_next"  # already in merged, now with ML values
            logger.info("Using ML predictions for {n} players", n=len(ml_map))
        except Exception as exc:
            logger.warning("ML prediction failed ({error}), falling back to ep_next", error=exc)

    player_ids = merged.index.tolist()
    element_types = sorted(merged["element_type"].unique().tolist())
    teams = merged["team"].unique().tolist()

    # FPL squad composition rules
    squad_min_play = {1: 1, 2: 3, 3: 3, 4: 1}  # min in starting XI
    squad_max_play = {1: 1, 2: 5, 3: 5, 4: 3}  # max in starting XI
    squad_select = {1: 2, 2: 5, 3: 5, 4: 3}  # total in 15-man squad

    model = Model(name="single_period_fpl", solver_name=CBC, sense=MAXIMIZE)

    # Decision variables
    squad_vars = {p: model.add_var(var_type=BINARY, name=f"squad[{p}]") for p in player_ids}
    lineup_vars = {p: model.add_var(var_type=BINARY, name=f"lineup[{p}]") for p in player_ids}
    captain_vars = {p: model.add_var(var_type=BINARY, name=f"captain[{p}]") for p in player_ids}
    vicecap_vars = {p: model.add_var(var_type=BINARY, name=f"vicecap[{p}]") for p in player_ids}

    # ---- Constraints ----
    model += sum(squad_vars[p] for p in player_ids) == 15  # squad_count
    model += sum(lineup_vars[p] for p in player_ids) == 11  # lineup_count
    model += sum(captain_vars[p] for p in player_ids) == 1  # captain_count
    model += sum(vicecap_vars[p] for p in player_ids) == 1  # vicecap_count

    for p in player_ids:
        model += lineup_vars[p] <= squad_vars[p]  # lineup_squad_rel
        model += captain_vars[p] <= lineup_vars[p]  # captain_lineup_rel
        model += vicecap_vars[p] <= lineup_vars[p]  # vicecap_lineup_rel
        model += captain_vars[p] + vicecap_vars[p] <= 1  # cap_vc_rel

    # Position counts in starting XI
    for t in element_types:
        players_of_type = [p for p in player_ids if merged.loc[p, "element_type"] == t]
        model += sum(lineup_vars[p] for p in players_of_type) >= squad_min_play.get(t, 0)
        model += sum(lineup_vars[p] for p in players_of_type) <= squad_max_play.get(t, 0)

    # Position counts in squad
    for t in element_types:
        players_of_type = [p for p in player_ids if merged.loc[p, "element_type"] == t]
        model += sum(squad_vars[p] for p in players_of_type) == squad_select.get(t, 0)

    # Budget (now_cost is in tenths, e.g. 80 = £8.0m)
    model += sum(merged.loc[p, "now_cost"] / 10 * squad_vars[p] for p in player_ids) <= budget

    # Max 3 players per team
    for team_name in teams:
        team_players = [p for p in player_ids if merged.loc[p, "team"] == team_name]
        model += sum(squad_vars[p] for p in team_players) <= 3

    # ---- Objective ----
    # Maximise: sum(ep_next * (lineup + captain + 0.1 * vicecap))
    model.objective = sum(
        merged.loc[p, target_col] * (lineup_vars[p] + captain_vars[p] + 0.1 * vicecap_vars[p])
        for p in player_ids
    )

    # ---- Solve ----
    t0 = time.time()
    logger.info(
        "Solving single-period FPL (budget=£{budget}m, players={n}, solver=cbc)",
        budget=budget,
        n=len(player_ids),
    )

    max_seconds = time_limit if time_limit else 300
    status = model.optimize(max_seconds=max_seconds)
    solve_time = time.time() - t0

    if status not in (OptimizationStatus.OPTIMAL, OptimizationStatus.FEASIBLE):
        logger.warning("Solver returned status: {status}", status=status)
        msg = f"Solver failed with status: {status}"
        raise RuntimeError(msg)

    # ---- Extract solution ----
    chosen_ids = [p for p in player_ids if squad_vars[p].x >= 0.5]
    lineup_ids = [p for p in player_ids if lineup_vars[p].x >= 0.5]
    cap_ids = [p for p in player_ids if captain_vars[p].x >= 0.5]
    vice_ids = [p for p in player_ids if vicecap_vars[p].x >= 0.5]

    player_lookup = {p.id: p for p in players}

    squad_players = [player_lookup[pid] for pid in chosen_ids]
    starting_11 = [player_lookup[pid] for pid in lineup_ids]
    bench = [p for p in squad_players if p.id not in set(lineup_ids)]

    captain_player = player_lookup[cap_ids[0]] if cap_ids else None
    vice_player = player_lookup[vice_ids[0]] if vice_ids else None

    total_xp = 0.0
    lineup_set = set(lineup_ids)
    cap_set = set(cap_ids)
    vice_set = set(vice_ids)
    for pid in chosen_ids:
        mult = 0.0
        if pid in lineup_set:
            mult += 1.0
        if pid in cap_set:
            mult += 1.0
        if pid in vice_set:
            mult += 0.1
        p = player_lookup[pid]
        total_xp += mult * p.ep_next

    solver_status = "optimal" if status == OptimizationStatus.OPTIMAL else "feasible"

    result = OptimizationResult(
        squad=squad_players,
        starting_11=starting_11,
        bench=bench,
        captain=captain_player,
        vice_captain=vice_player,
        total_expected_points=round(total_xp, 2),
        total_cost=round(sum(p.price for p in squad_players), 1),
        gameweek=horizon_gw,
        solver_status=solver_status,
        solve_time_seconds=round(solve_time, 2),
    )
    return result


__all__ = ["solve_single_period"]
