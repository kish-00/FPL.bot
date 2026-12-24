"""Transfer Agent — Recommend optimal FPL transfers.

Analyzes fixture difficulty and player form to recommend which players to
transfer IN and OUT for upcoming gameweeks.
"""

from __future__ import annotations

from typing import Optional

from fplbot.core.models import Player, Fixture
from fplbot.data.fetcher import fetch_players, fetch_fixtures


def recommend_transfers(
    current_squad: list[Player],
    gameweek: int,
    budget: float = 100.0,
    max_transfers: int = 2,
) -> dict:
    """Recommend which players to transfer IN and OUT.

    Args:
        current_squad: Current 15-player squad as Player models.
        gameweek: Target gameweek number for fixture analysis.
        budget: Available transfer budget (typically £100m squad).
        max_transfers: Maximum number of transfers to recommend.

    Returns:
        dict with transfers_in, transfers_out, expected_points_gain,
        and wildcard_recommendation.
    """
    upcoming_fixtures = fetch_fixtures()
    upcoming_gw_fixtures = [
        f for f in upcoming_fixtures if f.gameweek == gameweek
    ]

    # Build fixture difficulty lookup: team_id -> difficulty (1=easiest, 5=hardest)
    fixture_difficulty: dict[int, int] = {}
    for fx in upcoming_gw_fixtures:
        if fx.difficulty_h is not None:
            fixture_difficulty[fx.team_h] = fx.difficulty_h
        if fx.difficulty_a is not None:
            fixture_difficulty[fx.team_a] = fx.difficulty_a

    # Score current squad players (lower difficulty = better fixtures = keep)
    squad_out_candidates = []
    for p in current_squad:
        team_difficulty = fixture_difficulty.get(p.team_id, 3)
        # Higher difficulty + lower form = candidate for transfer out
        score = team_difficulty * 2 - p.form
        squad_out_candidates.append((p, score))

    squad_out_candidates.sort(key=lambda x: x[1], reverse=True)

    # Build free agent pool from all players not in squad
    all_players = fetch_players()
    squad_ids = {p.id for p in current_squad}
    free_agents = [p for p in all_players if p.id not in squad_ids and p.is_available]

    # Score free agents (lower difficulty + higher form + better value)
    free_agent_candidates = []
    for p in free_agents:
        team_difficulty = fixture_difficulty.get(p.team_id, 3)
        if p.price <= 0:
            continue
        # Value = form / price, adjusted by fixture ease (lower difficulty = better)
        value_score = (p.form / p.price) * (6 - team_difficulty)
        free_agent_candidates.append((p, value_score))

    free_agent_candidates.sort(key=lambda x: x[1], reverse=True)

    # Match transfers: out worst performers, in best free agents within budget
    transfers_in = []
    transfers_out = []
    total_cost_delta = 0.0
    total_expected_gain = 0.0

    for i in range(min(max_transfers, len(squad_out_candidates), len(free_agent_candidates))):
        out_player, out_score = squad_out_candidates[i]
        in_player, in_score = free_agent_candidates[i]

        cost_delta = in_player.price - out_player.price
        if cost_delta > budget:
            continue  # Skip if over budget

        expected_gain = in_player.form - out_player.form + (out_score - in_score) * 0.5

        transfers_out.append({
            "player": out_player.web_name,
            "team": out_player.team_name,
            "position": out_player.position,
            "price": out_player.price,
            "form": out_player.form,
            "reason": f"Difficult fixture ({fixture_difficulty.get(out_player.team_id, 3)}/5)",
        })

        transfers_in.append({
            "player": in_player.web_name,
            "team": in_player.team_name,
            "position": in_player.position,
            "price": in_player.price,
            "form": in_player.form,
            "reason": f"Favorable fixture ({fixture_difficulty.get(in_player.team_id, 3)}/5) + good form",
        })

        total_cost_delta += cost_delta
        total_expected_gain += expected_gain

    # Wildcard recommendation
    wildcard_recommendation = None
    if max_transfers >= 2 and len(squad_out_candidates) >= 3:
        wildcard_recommendation = {
            "recommended": len(squad_out_candidates) >= 4,
            "rationale": "Multiple players with difficult fixtures suggest wildcard consideration",
            "players_to_move": [p.web_name for p, _ in squad_out_candidates[:4]],
        }

    return {
        "transfers_in": transfers_in,
        "transfers_out": transfers_out,
        "total_cost_delta": round(total_cost_delta, 1),
        "expected_points_gain": round(total_expected_gain, 1),
        "wildcard_recommendation": wildcard_recommendation,
        "gameweek": gameweek,
        "fixture_difficulty": fixture_difficulty,
    }
