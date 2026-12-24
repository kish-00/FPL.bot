"""Draft Agent — Build optimal FPL draft squad using existing optimizer.

Wraps fplbot.optimize.single_period.solve_single_period() to select an
optimal 15-player squad using your existing CBC MILP solver and ML predictions.
"""

from __future__ import annotations

from typing import Optional

from fplbot.data.fetcher import fetch_players
from fplbot.optimize.single_period import solve_single_period


def draft_agent(
    budget: float = 100.0,
    use_ml: bool = True,
    horizon_gw: Optional[int] = None,
) -> dict:
    """Build optimal draft squad using existing optimizer.

    Args:
        budget: Squad budget in millions (default £100m).
        use_ml: Use ML predictions instead of FPL ep_next.
        horizon_gw: Target gameweek number.

    Returns:
        dict with squad, captain, vice_captain, total_xp, total_cost,
        formation, and solver_status.
    """
    result = solve_single_period(
        budget=budget,
        horizon_gw=horizon_gw,
        use_ml=use_ml,
    )

    squad_players = result.squad
    starting_11 = result.starting_11
    bench = result.bench

    return {
        "squad": [
            {
                "id": p.id,
                "name": p.web_name,
                "position": p.position,
                "team": p.team_name,
                "price": p.price,
                "form": p.form,
                "xP": p.ep_next,
                "selected_by_percent": p.selected_by_percent,
                "chance_of_playing": p.chance_of_playing_next_round,
            }
            for p in squad_players
        ],
        "starting_11": [p.web_name for p in starting_11],
        "bench": [p.web_name for p in bench],
        "captain": result.captain.web_name if result.captain else None,
        "vice_captain": result.vice_captain.web_name if result.vice_captain else None,
        "total_xp": result.total_expected_points,
        "total_cost": result.total_cost,
        "formation": result.squad[0].position if result.squad else None,
        "solver_status": result.solver_status,
        "solve_time_seconds": result.solve_time_seconds,
        "gameweek": result.gameweek,
    }
