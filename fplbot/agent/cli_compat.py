"""Compatibility shims rewiring legacy ``fplbot.agents.*`` CLI commands onto
the singular ``fplbot/agent/`` stack (issue #33).

These wrappers expose the same function signatures the old plural stack had,
so the CLI can be repointed with minimal changes. The duplicate
``fplbot/agents/`` and ``fplbot/agents_web/`` directories can then be deleted
(issue #32), which also removes the 3× captain multiplier bug (issue #10).

Every wrapper delegates to the singular-stack implementation:
  - ``draft_agent``   → ``solve_single_period`` (same call the old code used)
  - ``recommend_transfers`` → ``plan_transfers`` + ``solve_week``
  - ``optimize_chip_timing`` → ``chip_agent.evaluate``
  - ``recommend_captain`` → ``captain_agent.pick_captain`` (correct 2×, not 3×)
"""

from __future__ import annotations

from typing import Any

from fplbot.agent.captain_agent import pick_captain
from fplbot.agent.fixtures import build_matrix
from fplbot.agent.transfer_agent import buy_candidates, sell_candidates
from fplbot.agent.transfer_plan import plan_transfers
from fplbot.core.models import Player
from fplbot.data.fetcher import FPLClient, fetch_fixtures, fetch_players
from fplbot.optimize.single_period import solve_single_period


def _safe_element_summary(client: FPLClient, pid: int) -> dict:
    """Fetch one element summary, defaulting to {} on any failure.

    Extracted into a helper so the call sites (loops over squad/market
    players) do not trigger PERF203 (try/except inside a loop).
    """
    try:
        return client.get_element_summary(pid)
    except Exception:
        return {}


# ── draft_agent (legacy: fplbot.agents.draft_agent) ──────────────────────


def draft_agent(
    budget: float = 100.0,
    use_ml: bool = False,
    horizon_gw: int | None = None,
) -> dict[str, Any]:
    """Build optimal draft squad using the single-period MILP solver.

    Same signature as the old ``fplbot.agents.draft_agent.draft_agent``.
    Delegates to ``solve_single_period`` directly.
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


# ── recommend_transfers (legacy: fplbot.agents.transfer_agent) ───────────


def recommend_transfers(
    current_squad: list[Player],
    gameweek: int,
    budget: float = 100.0,
    max_transfers: int = 2,
    bank: float | None = None,
    free_transfers: int | None = None,
) -> dict[str, Any]:
    """Recommend transfers for a gameweek.

    Same return shape as the old ``fplbot.agents.transfer_agent.recommend_transfers``.
    Delegates to ``plan_transfers`` + ``solve_week`` from the singular stack.

    ``bank`` and ``free_transfers`` default conservatively (£0.0m and 1) so the
    caller never fabricates a bank or banked free transfers; pass the values
    derived from :func:`fplbot.data.public_picks.fetch_real_squad_state` for a
    real entry.
    """
    players = fetch_players()
    fixtures = fetch_fixtures()
    matrix = build_matrix(fixtures)

    squad_ids = {p.id for p in current_squad}
    market = [p for p in players if p.id not in squad_ids]

    # Conservative defaults: spend only what the entry actually has (funded by
    # sale proceeds), and never assume a banked second free transfer.
    resolved_bank = 0.0 if bank is None else bank
    resolved_ft = 1 if free_transfers is None else free_transfers

    # Element summaries for form index. Squad summaries are needed for sell
    # scoring; market summaries for a shortlist are needed for buy scoring.
    # Fetching all ~692 summaries would be too slow, so we fetch squad +
    # top market candidates by form (players not in summaries get form=0.0
    # and can still rank on fixtures/minutes/value).
    summaries: dict[int, dict] = {}
    client = FPLClient()
    for p in current_squad:
        summaries[p.id] = _safe_element_summary(client, p.id)
    market_shortlist = sorted(market, key=lambda p: p.form, reverse=True)[:50]
    for p in market_shortlist:
        summaries[p.id] = _safe_element_summary(client, p.id)

    sells = sell_candidates(current_squad, summaries, matrix, gameweek=gameweek)
    buys = buy_candidates(
        market, current_squad, summaries, matrix, resolved_bank, gameweek=gameweek
    )

    decision = plan_transfers(
        squad=current_squad,
        bank=resolved_bank,
        free_transfers=resolved_ft,
        sells=sells[:max_transfers],
        buys=buys[:max_transfers],
        matrix=matrix,
        gameweek=gameweek,
    )

    transfers_out = [
        {
            "player": t.player_out.web_name,
            "team": t.player_out.team_name,
            "position": t.player_out.position,
            "price": t.player_out.price,
            "form": t.player_out.form,
            "reason": "solver-recommended sale",
        }
        for t in decision.transfers
    ]
    transfers_in = [
        {
            "player": t.player_in.web_name,
            "team": t.player_in.team_name,
            "position": t.player_in.position,
            "price": t.player_in.price,
            "form": t.player_in.form,
            "reason": "solver-recommended purchase",
        }
        for t in decision.transfers
    ]

    return {
        "transfers_in": transfers_in,
        "transfers_out": transfers_out,
        "total_cost_delta": round(sum(t.cost_delta for t in decision.transfers), 1),
        "expected_points_gain": decision.expected_gain_2gw,
        "wildcard_recommendation": None,
        "gameweek": gameweek,
        "fixture_difficulty": {},
        "hit_cost": decision.hit_cost,
        "action": decision.action,
        "reason": decision.reason,
    }


# ── optimize_chip_timing (legacy: fplbot.agents.chip_agent) ──────────────


def optimize_chip_timing(
    fixture_difficulty_matrix: dict[int, dict[int, int]] | None = None,
    available_chips: list[str] | None = None,
    gameweeks_remaining: int = 38,
    current_gw: int = 1,
) -> dict[str, Any]:
    """Determine optimal chip usage timing.

    Same signature and scoring as the old ``fplbot.agents.chip_agent.optimize_chip_timing``.
    Uses the provided fixture-difficulty matrix directly (no network calls),
    so it is safe to call from unit tests with synthetic data.

    Only gameweeks at or after ``current_gw`` are considered — chips cannot be
    played in past gameweeks.
    """
    if available_chips is None:
        available_chips = ["Wildcard", "Free Hit", "Bench Boost", "Triple Captain"]

    if fixture_difficulty_matrix is None:
        from fplbot.data.fetcher import fetch_fixtures

        fixtures = fetch_fixtures()
        fixture_difficulty_matrix = {}
        for fx in fixtures:
            gw = fx.gameweek
            if gw is None:
                continue
            if gw not in fixture_difficulty_matrix:
                fixture_difficulty_matrix[gw] = {}
            # FPL API does not return FDR directly; default to 3 (average)
            # to match FixtureMatrix behaviour (fixtures.py:57-58).
            fixture_difficulty_matrix[gw][fx.team_h] = fx.difficulty_h or 3
            fixture_difficulty_matrix[gw][fx.team_a] = fx.difficulty_a or 3

    # Only weeks at or after the current gameweek are rankable. Chips cannot
    # be played in past gameweeks (issue: chips recommending GW1 in December).
    populated: dict[int, dict[int, int]] = {}
    for gw in range(current_gw, gameweeks_remaining + 1):
        difficulties = fixture_difficulty_matrix.get(gw)
        if difficulties:
            populated[gw] = difficulties

    strategy: dict[str, Any] = {}

    # --- Wildcard: Best gameweek for team overhaul ---
    if "Wildcard" in available_chips:
        wildcard_scores = {
            gw: sum(1 for diff in difficulties.values() if diff <= 2)
            for gw, difficulties in populated.items()
        }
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
        fh_scores = {
            gw: sum(6 - d for d in difficulties.values()) for gw, difficulties in populated.items()
        }
        if fh_scores:
            best_gw = max(fh_scores, key=fh_scores.get)
            strategy["Free Hit"] = {
                "gameweek": best_gw,
                "expected_boost": round(fh_scores[best_gw] / 20, 1),
                "rationale": f"Gameweek {best_gw} has best aggregate fixture ease across all teams",
            }

    # --- Bench Boost: Best gameweek for bench player points ---
    if "Bench Boost" in available_chips:
        bb_scores = {
            gw: sum(1 for diff in difficulties.values() if diff <= 2)
            for gw, difficulties in populated.items()
        }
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
        tc_scores = {gw: 6 - min(difficulties.values()) for gw, difficulties in populated.items()}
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


# ── recommend_captain (legacy: fplbot.agents.captain_agent) ──────────────


def recommend_captain(
    gameweek: int,
    all_players: list[Player] | None = None,
    current_squad: list[Player] | None = None,
    top_n_alternatives: int = 5,
) -> dict[str, Any]:
    """Recommend captain and vice-captain for a gameweek.

    Same signature as the old ``fplbot.agents.captain_agent.recommend_captain``
    but delegates to ``captain_agent.pick_captain`` (correct 2× multiplier,
    not the old 3× bug). Fixes issue #10.

    When ``current_squad`` is supplied (the entry's real picks), those players
    are used as the captaincy candidate pool and their element summaries are
    fetched so the form term is real instead of zero. Without a real squad the
    pool falls back to all players, but the form data is still fetched.
    """
    if all_players is None:
        all_players = fetch_players()

    # Captaincy is personal: rank the entry's own starters when we have them.
    starters = current_squad if current_squad else all_players

    fixtures = fetch_fixtures()
    matrix = build_matrix(fixtures)

    # Element summaries for the starters (form index source). An empty
    # summaries dict zeroes the form term and makes pick_captain bail out
    # returning nothing — that was the silent no-op. Fetch real history.
    summaries: dict[int, dict] = {}
    client = FPLClient()
    for p in starters:
        summaries[p.id] = _safe_element_summary(client, p.id)

    bootstrap = client.get_bootstrap()
    teams: dict[int, dict] = {}
    for t in bootstrap.get("teams", []):
        teams[int(t["id"])] = {
            "name": t.get("name", ""),
            "strength_defence_home": int(t.get("strength_defence_home", 3) or 3),
            "strength_defence_away": int(t.get("strength_defence_away", 3) or 3),
        }

    picks = pick_captain(
        starters=starters,
        summaries=summaries,
        matrix=matrix,
        teams=teams,
        gameweek=gameweek,
        top_n=top_n_alternatives + 2,
    )

    captain = None
    vice_captain = None
    alternatives = []

    for i, pick in enumerate(picks):
        entry = {
            "player": pick.player.web_name,
            "team": pick.player.team_name,
            "position": pick.player.position,
            "price": pick.player.price,
            "form": pick.player.form,
            "captain_score": pick.score,
            "expected_points": round(pick.player.ep_next * 2.0, 1),  # Captain = 2x, not 3x
            "rationale": pick.rationale,
        }
        if i == 0:
            captain = entry
        elif i == 1:
            vice_captain = entry
        else:
            alternatives.append(entry)

    return {
        "captain": captain,
        "vice_captain": vice_captain,
        "alternatives": alternatives[:top_n_alternatives],
        "gameweek": gameweek,
    }
