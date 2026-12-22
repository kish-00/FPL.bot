"""Goalkeeper selection optimization.

Ported from notebooks/goalkeeper_problem.ipynb. Chooses between a starting
lineup goalkeeper and a bench goalkeeper using sasoptpy + CBC.
"""

from __future__ import annotations

try:
    import sasoptpy as so
    _HAS_SASOPT = True
except ImportError:  # pragma: no cover
    so = None  # type: ignore[assignment]
    _HAS_SASOPT = False

import pandas as pd


def solve_goalkeeper_selection(
    gk_candidates: pd.DataFrame,
    budget_for_gk: float = 10.0,
    solver: str = "cbc",
) -> dict:
    """Select starting and bench goalkeepers.

    Parameters
    ----------
    gk_candidates : pd.DataFrame
        Goalkeeper-level data with columns including 'now_cost' and
        'expected_points' (or similar scoring column).
    budget_for_gk : float
        Budget allocated to goalkeepers (default 10.0 = £10.0m).
    solver : str
        Solver name (default 'cbc').

    Returns
    -------
    dict
        Selection result or error info if sasoptpy is unavailable.
    """
    if not _HAS_SASOPT:
        return {
            "error": "sasoptpy is not installed. Install with: pip install sasoptpy>=1.0.5a0",
        }

    players = gk_candidates.index.to_list()
    model = so.Model(name="goalkeeper_selection")

    start = model.add_variables(players, name="start", vartype=so.binary)
    bench = model.add_variables(players, name="bench", vartype=so.binary)

    # Exactly 1 starter, 1 bench
    model.add_constraint(so.expr_sum(start[p] for p in players) == 1, name="one_starter")
    model.add_constraint(so.expr_sum(bench[p] for p in players) == 1, name="one_bench")

    # Starter and bench must be different players
    for p in players:
        model.add_constraint(start[p] + bench[p] <= 1, name=f"distinct_{p}")

    # Budget
    if "now_cost" in gk_candidates.columns:
        model.add_constraint(
            so.expr_sum(
                gk_candidates.loc[p, "now_cost"] * (start[p] + bench[p])
                for p in players
            )
            <= budget_for_gk * 10,
            name="gk_budget",
        )

    # Objective: maximize expected points of starter
    pts_col = "expected_points" if "expected_points" in gk_candidates.columns else "total_points"
    if pts_col in gk_candidates.columns:
        model.set_objective(
            so.expr_sum(gk_candidates.loc[p, pts_col] * start[p] for p in players),
            sense=so.MAX,
            name="maximize_starter_points",
        )
    else:
        model.set_objective(so.expr_sum(start[p] for p in players), sense=so.MAX)

    result = model.solve(solver=solver)

    starter = [p for p in players if start[p].get_value() == 1]
    bench_player = [p for p in players if bench[p].get_value() == 1]

    return {
        "model": model,
        "result": result,
        "starter": starter[0] if starter else None,
        "bench": bench_player[0] if bench_player else None,
        "objective": model.get_objective_value(),
    }
