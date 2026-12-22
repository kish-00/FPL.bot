"""Single-period FPL squad optimization.

Ported from notebooks/single_period.ipynb. Builds a sasoptpy model that
selects a 15-player squad and starting lineup within a budget, maximizing
expected points for a single gameweek.
"""

from __future__ import annotations

try:
    import sasoptpy as so
    _HAS_SASOPT = True
except ImportError:  # pragma: no cover - sasoptpy may not be installed
    so = None  # type: ignore[assignment]
    _HAS_SASOPT = False

import pandas as pd


def solve_single_period_fpl(
    merged_data: pd.DataFrame,
    team_data: pd.DataFrame,
    type_data: pd.DataFrame,
    budget: float = 100.0,
    solver: str = "cbc",
) -> dict:
    """Solve the single-period FPL squad selection problem.

    Parameters
    ----------
    merged_data : pd.DataFrame
        Player-level data indexed by player id (as returned by data.get_merged_data).
    team_data : pd.DataFrame
        Team reference data.
    type_data : pd.DataFrame
        Element type reference data.
    budget : float
        Total squad budget in £m (default 100.0).
    solver : str
        Solver name passed to sasoptpy (default 'cbc').

    Returns
    -------
    dict
        Dictionary with keys: 'model', 'squad', 'lineup', 'captain',
        'vicecaptain', 'objective'. Returns an informative error dict if
        sasoptpy is not installed.
    """
    if not _HAS_SASOPT:
        return {
            "error": "sasoptpy is not installed. Install with: pip install sasoptpy>=1.0.5a0",
        }

    players = merged_data.index.to_list()

    model = so.Model(name="single_period_fpl")

    # Decision variables
    squad = model.add_variables(players, name="squad", vartype=so.binary)
    lineup = model.add_variables(players, name="lineup", vartype=so.binary)
    captain = model.add_variables(players, name="captain", vartype=so.binary)
    vicecap = model.add_variables(players, name="vicecaptain", vartype=so.binary)

    # Constraints
    # Exactly 15 players in squad
    model.add_constraint(so.expr_sum(squad[p] for p in players) == 15, name="squad_size")

    # Exactly 11 in starting lineup
    model.add_constraint(so.expr_sum(lineup[p] for p in players) == 11, name="lineup_size")

    # Lineup players must be in squad
    for p in players:
        model.add_constraint(lineup[p] <= squad[p], name=f"lineup_in_squad_{p}")

    # Exactly 1 captain and 1 vice-captain, both in lineup
    model.add_constraint(so.expr_sum(captain[p] for p in players) == 1, name="one_captain")
    model.add_constraint(so.expr_sum(vicecap[p] for p in players) == 1, name="one_vicecaptain")
    for p in players:
        model.add_constraint(captain[p] <= lineup[p], name=f"captain_in_lineup_{p}")
        model.add_constraint(vicecap[p] <= lineup[p], name=f"vicecap_in_lineup_{p}")
    # Captain and vice-captain must be different players
    for p in players:
        model.add_constraint(captain[p] + vicecap[p] <= 1, name=f"captain_neq_vicecap_{p}")

    # Budget constraint (now_cost is in tenths of £m)
    if "now_cost" in merged_data.columns:
        model.add_constraint(
            so.expr_sum(merged_data.loc[p, "now_cost"] * squad[p] for p in players)
            <= budget * 10,
            name="budget",
        )

    # Position constraints (2 GK, 5 DEF, 5 MID, 3 FWD)
    position_limits = {1: (2, 2), 2: (5, 5), 3: (5, 5), 4: (3, 3)}
    if "element_type" in merged_data.columns:
        for etype, (min_n, max_n) in position_limits.items():
            et_players = [p for p in players if merged_data.loc[p, "element_type"] == etype]
            if et_players:
                model.add_constraint(
                    so.expr_sum(squad[p] for p in et_players) >= min_n,
                    name=f"pos{min_n}_min_et{etype}",
                )
                model.add_constraint(
                    so.expr_sum(squad[p] for p in et_players) <= max_n,
                    name=f"pos{max_n}_max_et{etype}",
                )

    # Max 3 players per team
    if "team" in merged_data.columns:
        for tid in merged_data["team"].unique():
            team_players = [p for p in players if merged_data.loc[p, "team"] == tid]
            if team_players:
                model.add_constraint(
                    so.expr_sum(squad[p] for p in team_players) <= 3,
                    name=f"max3_team_{tid}",
                )

    # Objective: maximize expected points (total_points proxy) for lineup,
    # with captain double points
    if "total_points" in merged_data.columns:
        obj = so.expr_sum(
            merged_data.loc[p, "total_points"] * lineup[p] for p in players
        ) + so.expr_sum(
            merged_data.loc[p, "total_points"] * captain[p] for p in players
        )
        model.set_objective(obj, sense=so.MAX, name="maximize_points")
    else:
        # Fallback: just maximize squad size
        model.set_objective(so.expr_sum(squad[p] for p in players), sense=so.MAX)

    # Solve
    result = model.solve(solver=solver)

    squad_selected = [p for p in players if squad[p].get_value() == 1]
    lineup_selected = [p for p in players if lineup[p].get_value() == 1]
    captain_selected = [p for p in players if captain[p].get_value() == 1]
    vice_selected = [p for p in players if vicecap[p].get_value() == 1]

    return {
        "model": model,
        "result": result,
        "squad": squad_selected,
        "lineup": lineup_selected,
        "captain": captain_selected[0] if captain_selected else None,
        "vicecaptain": vice_selected[0] if vice_selected else None,
        "objective": model.get_objective_value() if model.get_objective_value() is not None else None,
    }
