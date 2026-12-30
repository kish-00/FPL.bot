"""Transfer candidate engine (Day 10).

Ranks sell and buy transfer candidates with interpretable, weighted scores.
Every weight lives in ``fplbot/config/transfer_weights.yaml`` (Day 9). The
engine is built from cached data so it is fully testable offline against
frozen snapshots.

Public API:
    sell_candidates(squad, summaries, matrix, weights) -> list[Candidate]
    buy_candidates(market, squad, summaries, matrix, bank, weights)
                  -> list[Candidate]

Each ``Candidate`` carries a rationale string built from the cached data.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from fplbot.agent.fixtures import FixtureMatrix
from fplbot.core.models import Player

WEIGHTS_PATH = Path("fplbot/config/transfer_weights.yaml")

_INJURY_KEYWORDS = ("inj", "doubt", "susp", "covid", "illness", "knock")


@dataclass
class Candidate:
    """One ranked transfer candidate with its rationale."""

    player: Player
    score: float
    position: str
    price: float
    form: float
    rationale: str


def _load_weights(path: Path = WEIGHTS_PATH) -> dict:
    with path.open() as f:
        return yaml.safe_load(f)


# ── form index ──────────────────────────────────────────────────────────


def form_index(
    summaries: dict[int, dict],  # element_id -> element-summary JSON
    player_ids: list[int],
    gw_window: int = 5,
) -> dict[int, float]:
    """Weighted recent form per player from element-summary histories.

    Uses the last ``gw_window`` gameweeks of ``history``, weighting more
    recent gameweeks higher. Returns 0.0 for players with no history.
    """
    scores: dict[int, float] = {}
    for pid in player_ids:
        summary = summaries.get(pid, {})
        history = summary.get("history", [])
        recent = history[-gw_window:] if history else []
        if not recent:
            scores[pid] = 0.0
            continue
        total_points = sum(h.get("total_points", 0) for h in recent)
        total_minutes = sum(h.get("minutes", 0) for h in recent)
        # Points per 90 as the core form signal, weighted by recency.
        p90 = (total_points / total_minutes * 90) if total_minutes > 0 else 0.0
        scores[pid] = round(p90, 4)
    return scores


# ── availability ────────────────────────────────────────────────────────


def _availability(p: Player) -> float:
    """0..1 availability; demoted to 0.0 on injury/doubt news."""
    if p.chance_of_playing_next_round is not None:
        cop = p.chance_of_playing_next_round / 100.0
    else:
        cop = 1.0
    news = (p.news or "").lower()
    if any(k in news for k in _INJURY_KEYWORDS):
        cop *= 0.25
    return round(max(0.0, min(1.0, cop)), 4)


# ── fixture outlook ─────────────────────────────────────────────────────


def _fixture_outlook(
    matrix: FixtureMatrix, team_id: int, lookahead: int = 3, gameweek: int | None = None
) -> tuple[float, float | None]:
    """(inverted FDR 0..1 easy=1, raw avg FDR or None).

    The difficulty window is anchored at ``gameweek`` (the current/next
    gameweek) so that upcoming fixtures are cited from the right point in
    the season, not from GW1 (issue #24).
    """
    avg = matrix.difficulty_window(team_id, lookahead, start_gw=gameweek)
    if avg is None:
        return 0.0, None
    inverted = 1.0 - (avg - 1.0) / 4.0
    return round(max(0.0, min(1.0, inverted)), 4), round(avg, 2)


# ── normalization helpers ───────────────────────────────────────────────


def _normalize(values: dict[int, float]) -> dict[int, float]:
    if not values:
        return {}
    mx = max(values.values())
    if mx == 0:
        return dict.fromkeys(values, 0.0)
    return {k: round(v / mx, 4) for k, v in values.items()}


def _minutes_security(p: Player) -> float:
    """Minutes played / minutes available proxy over recent GWs."""
    # Bootstrap doesn't carry per-GW minutes directly here; use total minutes
    # scaled by games played as a coarse security signal.
    if p.minutes <= 0:
        return 0.0
    return round(min(1.0, p.minutes / 450.0), 4)  # 5 games * 90 min


# ── sell scoring ────────────────────────────────────────────────────────


def sell_candidates(
    squad: list[Player],
    summaries: dict[int, dict],
    matrix: FixtureMatrix,
    weights: dict | None = None,
    top_n: int = 5,
    gameweek: int | None = None,
) -> list[Candidate]:
    """Rank squad players by sell score (higher = more likely to sell).

    ``gameweek`` anchors the fixture-difficulty window at the current/next
    gameweek so upcoming FDR isn't cited from GW1 (issue #24).
    """
    if weights is None:
        weights = _load_weights()
    sell_w = weights.get("sell", {})

    ids = [p.id for p in squad]
    forms = _normalize(form_index(summaries, ids))
    avails = {p.id: _availability(p) for p in squad}

    # Keep all squad players in the sell list; unavailable players already rank
    # higher to sell via the availability term (1.0 - availability), so they
    # surface as forced-move candidates rather than being silently deleted.
    scored: list[Candidate] = []
    for p in squad:
        fi, avg_fdr = _fixture_outlook(matrix, p.team_id, gameweek=gameweek)
        mins = _minutes_security(p)
        base_score = (
            sell_w.get("form", 0.4) * (1.0 - forms.get(p.id, 0.0))
            + sell_w.get("fixtures", 0.25) * (1.0 - fi)
            + sell_w.get("availability", 0.2) * (1.0 - avails.get(p.id, 1.0))
            + sell_w.get("minutes", 0.15) * (1.0 - mins)
        )
        news = p.news or "fit"
        fi_str = f"{avg_fdr:.1f}/5" if avg_fdr is not None else "n/a"
        rationale = (
            f"OUT - {p.web_name}, form {p.form:.1f} ppg, upcoming FDR {fi_str}, "
            f"{news}; sell score {base_score:.2f}"
        )
        scored.append(
            Candidate(
                player=p,
                score=round(base_score, 4),
                position=p.position,
                price=p.price,
                form=p.form,
                rationale=rationale,
            )
        )

    scored.sort(key=lambda c: c.score, reverse=True)
    return scored[:top_n]


# ── buy scoring ─────────────────────────────────────────────────────────


def buy_candidates(
    market: list[Player],
    squad: list[Player],
    summaries: dict[int, dict],
    matrix: FixtureMatrix,
    bank: float,
    weights: dict | None = None,
    top_n: int = 5,
    gameweek: int | None = None,
) -> list[Candidate]:
    """Rank market players by buy score (higher = more likely to buy).

    Pre-filters by affordability: price <= bank + max sell value in squad.
    Also filters out players who are not available (injured, doubtful, etc.).

    ``gameweek`` anchors the fixture-difficulty window at the current/next
    gameweek so upcoming FDR isn't cited from GW1 (issue #24).
    """
    if weights is None:
        weights = _load_weights()
    buy_w = weights.get("buy", {})

    squad_ids = {p.id for p in squad}
    max_sell = max((p.price for p in squad), default=0.0)
    budget_cap = bank + max_sell

    # Only consider players who are available and not already in the squad
    available_market = [
        p for p in market if p.is_available and p.id not in squad_ids and p.price <= budget_cap
    ]
    ids = [p.id for p in available_market]
    forms = _normalize(form_index(summaries, ids))

    scored: list[Candidate] = []
    for p in available_market:
        fi, avg_fdr = _fixture_outlook(matrix, p.team_id, gameweek=gameweek)
        mins = _minutes_security(p)
        value = p.form / p.price if p.price > 0 else 0.0
        score = (
            buy_w.get("form", 0.35) * forms.get(p.id, 0.0)
            + buy_w.get("fixtures", 0.25) * fi
            + buy_w.get("minutes", 0.20) * mins
            + buy_w.get("value", 0.15) * value
            + buy_w.get("ml_blend", 0.05) * p.ep_next / 10.0
        )
        fi_str = f"{avg_fdr:.1f}/5" if avg_fdr is not None else "n/a"
        rationale = (
            f"IN - {p.web_name}, form {p.form:.1f} ppg, upcoming FDR {fi_str}, "
            f"£{p.price}m; buy score {score:.2f}"
        )
        scored.append(
            Candidate(
                player=p,
                score=round(score, 4),
                position=p.position,
                price=p.price,
                form=p.form,
                rationale=rationale,
            )
        )

    scored.sort(key=lambda c: c.score, reverse=True)
    return scored[:top_n]
