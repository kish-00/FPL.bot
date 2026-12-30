"""Captain selection agent (Day 12).

Recommends a captain, a safe alternative, and a differential for each
gameweek. The score is a product of three explainable factors:

    captain_score = form index x fixture multiplier x opposition factor

- Form index: weighted recent points from element-summary histories.
- Fixture multiplier: inverted FDR for the team's own fixture, adjusted
  for home advantage.
- Opposition factor: inverse of the opponent's defensive strength (a
  generous defence raises the score).

Every pick carries a rationale string. When the top-scoring captain
coincides with a double gameweek, a Triple Captain flag is raised with
expected-value arithmetic for the chip evaluator to decide.
"""

from __future__ import annotations

from dataclasses import dataclass

from fplbot.agent.fixtures import FixtureMatrix
from fplbot.core.models import Player

_HOME_BONUS = 0.1  # home fixtures score slightly higher


@dataclass
class CaptainPick:
    """One captain recommendation with its rationale."""

    player: Player
    score: float
    form_index: float
    fixture_multiplier: float
    opposition_factor: float
    role: str  # "captain" | "safe_alternative" | "differential"
    rationale: str


def _form_index(summaries: dict[int, dict], player_ids: list[int]) -> dict[int, float]:
    """Weighted recent form (points per 90 over last 5 GWs), per player."""
    scores: dict[int, float] = {}
    for pid in player_ids:
        history = summaries.get(pid, {}).get("history", [])
        recent = history[-5:] if history else []
        if not recent:
            scores[pid] = 0.0
            continue
        total_points = sum(h.get("total_points", 0) for h in recent)
        total_minutes = sum(h.get("minutes", 0) for h in recent)
        scores[pid] = round((total_points / total_minutes * 90) if total_minutes else 0.0, 4)
    return scores


def _fixture_multiplier(matrix: FixtureMatrix, team_id: int, gameweek: int, is_home: bool) -> float:
    """Inverted FDR (easiest=1.0) with a small home bonus."""
    diff = matrix.difficulty(team_id, gameweek)
    if diff is None:
        return 1.0
    base = 1.0 - (diff - 1.0) / 4.0  # 1 (easiest) .. 0 (hardest)
    return round(base + (_HOME_BONUS if is_home else 0.0), 4)


def _opposition_factor(opponent_id: int, teams: dict[int, dict], is_home: bool) -> float:
    """Inverse of opponent defensive strength (generous defence -> higher).

    teams[team_id] should carry 'strength_defence_home' and
    'strength_defence_away' (1..5, higher = stronger defence).
    """
    t = teams.get(opponent_id, {})
    key = "strength_defence_home" if is_home else "strength_defence_away"
    strength = t.get(key, 3)
    # Inverse: weaker defence (low strength) -> higher factor, capped.
    return round(1.0 + (3.0 - strength) * 0.15, 4)


def pick_captain(
    starters: list[Player],
    summaries: dict[int, dict],
    matrix: FixtureMatrix,
    teams: dict[int, dict],
    gameweek: int,
    top_n: int = 3,
) -> list[CaptainPick]:
    """Rank likely starters by captain score; return top_n picks.

    Each pick carries form_index, fixture_multiplier, opposition_factor
    and a rationale string. The caller decides whether to raise a Triple
    Captain flag when the top pick is in a double gameweek.
    """
    ids = [p.id for p in starters]
    forms = _form_index(summaries, ids)
    if not forms or max(forms.values()) == 0:
        return []

    max_form = max(forms.values())

    scored: list[CaptainPick] = []
    for p in starters:
        # Home/away for this team in this gameweek.
        fx = matrix.fixtures_for(p.team_id, gameweek)
        is_home = any(f.is_home for f in fx) if fx else False
        opponent_id = fx[0].opponent_id if fx else None

        # Expected points is the primary driver; form adjusts ±50%.
        # This prevents a low-EP player in great form from outranking a
        # high-EP player in average form (captaincy by projection, not form).
        form_idx = forms.get(p.id, 0.0) / max_form
        form_factor = round(0.5 + 0.5 * form_idx, 4)  # 0.50 .. 1.00
        fix_m = _fixture_multiplier(matrix, p.team_id, gameweek, is_home)
        opp_f = _opposition_factor(opponent_id or 0, teams, is_home) if opponent_id else 1.0
        score = round(p.ep_next * fix_m * opp_f * form_factor, 4)

        rationale = (
            f"{p.web_name}: ep {p.ep_next:.1f} x fixture {fix_m:.2f} "
            f"x opposition {opp_f:.2f} x form {form_factor:.2f} = {score:.2f}"
        )
        scored.append(
            CaptainPick(
                player=p,
                score=score,
                form_index=round(form_idx, 4),
                fixture_multiplier=fix_m,
                opposition_factor=opp_f,
                role="",
                rationale=rationale,
            )
        )

    scored.sort(key=lambda c: c.score, reverse=True)

    # Assign roles: captain, safe alternative, differential.
    roles = ["captain", "safe_alternative", "differential"]
    for i, pick in enumerate(scored[:top_n]):
        pick.role = roles[i] if i < len(roles) else f"option_{i + 1}"

    return scored[:top_n]


def triple_captain_signal(
    top_pick: CaptainPick | None, matrix: FixtureMatrix, team_id: int, gameweek: int
) -> dict | None:
    """Raise a Triple Captain flag when the top pick is in a double gameweek.

    Returns a dict with expected-value arithmetic for the chip evaluator,
    or None when TC is not signaled.
    """
    if top_pick is None or top_pick.role != "captain":
        return None
    if not matrix.has_double(team_id, gameweek):
        return None
    # EV arithmetic: tripling (3x) vs doubling (2x) = +1x the player's
    # predicted points, weighted by the chance the fixture actually yields
    # points (inverse difficulty).
    diff = matrix.difficulty(team_id, gameweek)
    reliability = 1.0 - (diff - 1.0) / 4.0 if diff is not None else 0.5
    return {
        "chip": "Triple Captain",
        "player": top_pick.player.web_name,
        "base_multiplier": 2,
        "boosted_multiplier": 3,
        "extra_multiplier": 1,
        "reliability": round(reliability, 2),
        "signal": (
            f"TC candidate: {top_pick.player.web_name} in a double gameweek "
            f"(FDR {diff}/5, reliability {reliability:.2f})"
        ),
    }
