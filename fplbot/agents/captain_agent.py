"""Captain Agent — Recommend optimal captain/vice-captain each gameweek.

Analyzes player form, fixture difficulty, and opposition strength to
recommend captain and vice-captain selections.
"""

from __future__ import annotations

from typing import Optional

from fplbot.core.models import Player
from fplbot.data.fetcher import fetch_players, fetch_fixtures


def recommend_captain(
    gameweek: int,
    all_players: Optional[list[Player]] = None,
    top_n_alternatives: int = 5,
) -> dict:
    """Recommend captain and vice-captain for a gameweek.

    Args:
        gameweek: Target gameweek number.
        all_players: Optional list of all players (fetched if None).
        top_n_alternatives: Number of alternative captain options to return.

    Returns:
        dict with captain, vice_captain, and alternatives.
    """
    if all_players is None:
        all_players = fetch_players()

    upcoming_fixtures = fetch_fixtures()
    gw_fixtures = [f for f in upcoming_fixtures if f.gameweek == gameweek]

    # Build opposition strength lookup: team_id -> difficulty (1=easiest, 5=hardest)
    fixture_difficulty: dict[int, int] = {}
    for fx in gw_fixtures:
        if fx.difficulty_h is not None:
            fixture_difficulty[fx.team_h] = fx.difficulty_h
        if fx.difficulty_a is not None:
            fixture_difficulty[fx.team_a] = fx.difficulty_a

    # Score players for captaincy: form × fixture ease × price factor
    captain_candidates = []
    for p in all_players:
        if not p.is_available:
            continue
        if p.chance_of_playing_next_round is not None and p.chance_of_playing_next_round < 50:
            continue

        team_difficulty = fixture_difficulty.get(p.team_id, 3)
        fixture_ease = 6 - team_difficulty  # Higher = easier fixture

        # Captain score: form weight + fixture ease + selection ownership factor
        form_component = p.form * 2.0
        fixture_component = fixture_ease * 1.5
        ownership_component = min(p.selected_by_percent / 100.0, 1.0) * 0.5

        captain_score = form_component + fixture_component + ownership_component

        captain_candidates.append({
            "player": p.web_name,
            "team": p.team_name,
            "position": p.position,
            "price": p.price,
            "form": p.form,
            "fixture_difficulty": team_difficulty,
            "selected_by_percent": p.selected_by_percent,
            "captain_score": round(captain_score, 2),
            "expected_points": round(p.ep_next * 3.0, 1),  # Captain = 3x points
            "ownership": p.selected_by_percent,
            "rationale": f"Form {p.form:.1f} + fixture {team_difficulty}/5 + ownership {p.selected_by_percent:.0f}%",
        })

    # Sort by captain score descending
    captain_candidates.sort(key=lambda x: x["captain_score"], reverse=True)

    # Select captain (best) and vice-captain (second best, different team ideally)
    captain = captain_candidates[0] if captain_candidates else None

    vice_captain = None
    if len(captain_candidates) > 1:
        captain_team = captain["team"] if captain else None
        for candidate in captain_candidates[1:]:
            if candidate["team"] != captain_team:
                vice_captain = candidate
                break
        if vice_captain is None and len(captain_candidates) > 1:
            vice_captain = captain_candidates[1]

    alternatives = captain_candidates[2 : 2 + top_n_alternatives]

    return {
        "captain": captain,
        "vice_captain": vice_captain,
        "alternatives": alternatives,
        "gameweek": gameweek,
        "fixture_difficulty": fixture_difficulty,
        "total_candidates_analyzed": len(captain_candidates),
    }
