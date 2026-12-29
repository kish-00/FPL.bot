"""Chip Agent — Optimize chip usage across the FPL season.

Analyzes fixture difficulty matrix across 38 gameweeks to recommend optimal
timing for Wildcard (WC), Free Hit (FH), Bench Boost (BC), and Triple Captain (TC).
"""

from __future__ import annotations


def optimize_chip_timing(
    fixture_difficulty_matrix: dict[int, dict[int, int]] | None = None,
    available_chips: list[str] | None = None,
    gameweeks_remaining: int = 38,
) -> dict:
    """Determine optimal chip usage timing.

    Args:
        fixture_difficulty_matrix: dict of gameweek -> team_id -> difficulty (1-5).
                                   If None, fetched from FPL API.
        available_chips: List of chips still available (default all four).
        gameweeks_remaining: Number of gameweeks left in season.

    Returns:
        dict with chip strategies for WC, FH, BC, TC plus overall recommendation.
    """
    if available_chips is None:
        available_chips = ["Wildcard", "Free Hit", "Bench Boost", "Triple Captain"]

    # Fetch fixture data if matrix not provided
    if fixture_difficulty_matrix is None:
        from fplbot.data.fetcher import fetch_fixtures

        fixtures = fetch_fixtures()
        fixture_difficulty_matrix = {}
        for fx in fixtures:
            gw = fx.gameweek
            if gw not in fixture_difficulty_matrix:
                fixture_difficulty_matrix[gw] = {}
            if fx.difficulty_h is not None:
                fixture_difficulty_matrix[gw][fx.team_h] = fx.difficulty_h
            if fx.difficulty_a is not None:
                fixture_difficulty_matrix[gw][fx.team_a] = fx.difficulty_a

    # Only weeks that actually carry fixture difficulties are rankable. The
    # fetch path above can create a week entry before either side's
    # difficulty is recorded, and callers may pass blank weeks the same way;
    # such empty weeks must be ignored rather than scored (issue #8).
    # Built in gameweek order so score ties resolve to the earliest week.
    populated: dict[int, dict[int, int]] = {}
    for gw in range(1, gameweeks_remaining + 1):
        difficulties = fixture_difficulty_matrix.get(gw)
        if difficulties:
            populated[gw] = difficulties

    strategy = {}

    # --- Wildcard: Best gameweek for team overhaul ---
    if "Wildcard" in available_chips:
        # GW with most teams having favorable fixtures (difficulty <= 2)
        wildcard_scores = {}
        for gw, difficulties in populated.items():
            easy_teams = sum(1 for diff in difficulties.values() if diff <= 2)
            wildcard_scores[gw] = easy_teams

        if wildcard_scores:
            best_gw = max(wildcard_scores, key=wildcard_scores.get)
            strategy["Wildcard"] = {
                "gameweek": best_gw,
                "expected_boost": wildcard_scores[best_gw],
                "rationale": (
                    f"Gameweek {best_gw} has {wildcard_scores[best_gw]} teams "
                    "with favorable fixtures (difficulty <=2)"
                ),
            }

    # --- Free Hit: Best gameweek for single GW squad overhaul ---
    if "Free Hit" in available_chips:
        fh_scores = {}
        for gw, difficulties in populated.items():
            # Sum of inverse difficulty (easier = higher score)
            total_ease = sum(6 - d for d in difficulties.values())
            fh_scores[gw] = total_ease

        if fh_scores:
            best_gw = max(fh_scores, key=fh_scores.get)
            strategy["Free Hit"] = {
                "gameweek": best_gw,
                "expected_boost": round(fh_scores[best_gw] / 20, 1),
                "rationale": f"Gameweek {best_gw} has best aggregate fixture ease across all teams",
            }

    # --- Bench Boost: Best gameweek for bench player points ---
    if "Bench Boost" in available_chips:
        bb_scores = {}
        for gw, difficulties in populated.items():
            # Bench boost benefits from high-scoring fixtures (easy defense)
            easy_defense = sum(1 for diff in difficulties.values() if diff <= 2)
            bb_scores[gw] = easy_defense

        if bb_scores:
            best_gw = max(bb_scores, key=bb_scores.get)
            strategy["Bench Boost"] = {
                "gameweek": best_gw,
                "expected_boost": bb_scores[best_gw],
                "rationale": (
                    f"Gameweek {best_gw} has {bb_scores[best_gw]} teams "
                    "with easy defensive fixtures"
                ),
            }

    # --- Triple Captain: Best gameweek for 3x captain points ---
    if "Triple Captain" in available_chips:
        tc_scores = {}
        for gw, difficulties in populated.items():
            # Best single fixture (easiest overall)
            min_difficulty = min(difficulties.values())
            tc_scores[gw] = 6 - min_difficulty  # Easier = higher score

        if tc_scores:
            best_gw = max(tc_scores, key=tc_scores.get)
            strategy["Triple Captain"] = {
                "gameweek": best_gw,
                "expected_boost": tc_scores[best_gw],
                "rationale": (
                    f"Gameweek {best_gw} has easiest fixture "
                    f"(difficulty {6 - tc_scores[best_gw]}/5)"
                ),
            }

    # --- Overall strategy ---
    priority_order = sorted(
        strategy.keys(),
        key=lambda x: strategy[x].get("expected_boost", 0),
        reverse=True,
    )

    total_expected_boost = sum(s.get("expected_boost", 0) for s in strategy.values())

    strategy["overall_recommendation"] = {
        "priority_order": priority_order,
        "total_expected_boost": round(total_expected_boost, 1),
        "chips_available": available_chips,
    }

    return strategy
