"""Chip signal detection (Day 13).

For each of the next several gameweeks computes the signals that drive the
chip engine:

- is_double / is_blank (from the Day 5 FixtureMatrix)
- bench_strength: predicted points of the best four bench players
- captain_ceiling: best predicted individual score in the squad
- squad_health: injuries and form decay across the squad

These signals are mapped to chips in docs/chip-policy.md. Designed to be
tested offline against a frozen snapshot; a live wrapper prints the signals
table for the next five gameweeks.
"""

from __future__ import annotations

from dataclasses import dataclass

from fplbot.agent.fixtures import FixtureMatrix
from fplbot.core.models import Player


@dataclass
class ChipSignal:
    """Signals for a single gameweek."""

    gameweek: int
    is_double: bool  # any team plays twice this gameweek
    is_blank: bool  # any team plays zero times this gameweek
    bench_strength: float  # predicted points of best 4 bench players
    captain_ceiling: float  # best predicted individual score in squad
    squad_health: float  # 0..1, higher = healthier squad (fitness + form)


def _predicted_points(p: Player) -> float:
    """Per-gameweek expected-points proxy (FPL ep_next, fallback form)."""
    return p.ep_next if p.ep_next > 0 else p.form


def _squad_health(squad: list[Player]) -> float:
    """0..1 squad health: availability weighted by form.

    Demoted by injury/doubt news and low chance_of_playing; blended with
    recent form so a decayed squad scores low.
    """
    if not squad:
        return 0.0
    scores = []
    for p in squad:
        avail = 1.0
        if p.chance_of_playing_next_round is not None:
            avail = p.chance_of_playing_next_round / 100.0
        news = (p.news or "").lower()
        if any(k in news for k in ("inj", "doubt", "susp")):
            avail *= 0.3
        form = min(1.0, p.form / 8.0)  # 8 ppg ~ max
        scores.append(0.7 * avail + 0.3 * form)
    return round(sum(scores) / len(scores), 4)


def compute_signals(
    matrix: FixtureMatrix,
    squad: list[Player],
    gameweeks: list[int],
) -> list[ChipSignal]:
    """Compute chip signals for each gameweek in ``gameweeks``.

    is_double/is_blank are evaluated across ALL teams (not just the squad's)
    since a blank/double gameweek affects the whole league.
    """
    all_teams = sorted({tid for gw_teams in matrix._by_gw_team.values() for tid in gw_teams})
    signals: list[ChipSignal] = []

    for gw in gameweeks:
        doubles = matrix.doubles().get(gw, [])
        blanks = matrix.blanks(team_ids=all_teams).get(gw, [])
        is_double = len(doubles) > 0
        is_blank = len(blanks) > 0

        # Bench strength: best 4 bench players by predicted points.
        bench_candidates = sorted(squad, key=_predicted_points, reverse=True)[4:]
        bench_strength = round(sum(_predicted_points(p) for p in bench_candidates[:4]), 2)

        # Captain ceiling: best predicted individual score.
        captain_ceiling = round(max(_predicted_points(p) for p in squad), 2) if squad else 0.0

        signals.append(
            ChipSignal(
                gameweek=gw,
                is_double=is_double,
                is_blank=is_blank,
                bench_strength=bench_strength,
                captain_ceiling=captain_ceiling,
                squad_health=_squad_health(squad),
            )
        )

    return signals


def print_signals_table(signals: list[ChipSignal]) -> None:
    """Print a human-readable signals table (for the Day 13 eyeball check)."""
    print(
        f"{'GW':>4} | {'double':>6} | {'blank':>6} | {'bench':>6} | {'captain':>8} | {'health':>6}"
    )
    print("-" * 50)
    for s in signals:
        print(
            f"{s.gameweek:>4} | {str(s.is_double):>6} | {str(s.is_blank):>6} | "
            f"{s.bench_strength:>6} | {s.captain_ceiling:>8} | {s.squad_health:>6}"
        )
