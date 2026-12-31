"""Chip timing evaluator (Day 14).

Lookahead simulation over a 4-6 gameweek horizon: scores the baseline plan
(no chip) against playing each available chip in each candidate gameweek,
using predicted points plus the optimizer adapter for Wildcard/Free Hit
squad arithmetic. Recommends the maximum expected-value option, or hold.

Because chips are single-use, the evaluator also reasons about option value:
spending a chip now forecloses a stronger window later, and that is stated
in the recommendation.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from fplbot.agent.chip_signals import compute_signals
from fplbot.agent.fixtures import FixtureMatrix
from fplbot.agent.optimizer_adapter import SquadView, solve_week
from fplbot.core.models import Player

# Option-value penalty (in predicted points) for spending a single-use chip
# now instead of keeping it for a potentially stronger future window.
OPTION_VALUE_PENALTY = 2.0

# Minimum expected-value uplift over baseline to justify playing a chip.
MIN_CHIP_UPLIFT = 0.5


@dataclass
class ChipDecision:
    """Outcome of the chip timing evaluation."""

    chip: str | None  # None when HOLD
    gameweek: int | None
    why: str
    expected_value: float  # predicted points with the chip
    baseline_value: float  # predicted points without any chip
    uplift: float  # expected_value - baseline_value
    option_value_note: str  # what future window is given up, if any


def _squad_predicted_points(squad: list[Player]) -> float:
    return round(sum(p.ep_next if p.ep_next > 0 else p.form for p in squad), 2)


def _best_fifteen_points_within_budget(players: list[Player], budget: float) -> float:
    """Predicted points of the best legal 15-man squad within ``budget``.

    Free Hit lets you pick any 15 players, but they must still fit within the
    team's budget (bank + current squad value). Without a budget cap the
    evaluator would pick an illegal ~£130m squad (issue #28).

    Uses a greedy value-based selection with position caps; falls back to the
    top 15 by predicted points if no legal squad fits.
    """
    from collections import defaultdict

    # Position caps for a valid 15-man squad.
    pos_caps = {1: 2, 2: 5, 3: 5, 4: 3}

    # Sort by predicted-points-per-million (value) for greedy selection.
    scored = []
    for p in players:
        pp = p.ep_next if p.ep_next > 0 else p.form
        value = pp / p.price if p.price > 0 else 0.0
        scored.append((value, pp, p))

    scored.sort(key=lambda x: x[0], reverse=True)

    chosen: list[Player] = []
    pos_count: dict[int, int] = defaultdict(int)
    total_cost = 0.0

    for _, _pp, p in scored:
        if len(chosen) >= 15:
            break
        etype = p.element_type
        if pos_count.get(etype, 0) >= pos_caps.get(etype, 0):
            continue
        if total_cost + p.price > budget + 0.01:
            continue
        chosen.append(p)
        pos_count[etype] += 1
        total_cost += p.price

    if len(chosen) < 15:
        # Greedy failed to fill a legal squad; fall back to cheapest 15 that
        # at least respects position caps, sorted by predicted points.
        chosen = []
        pos_count = defaultdict(int)
        total_cost = 0.0
        for p in sorted(players, key=lambda x: x.price):
            if len(chosen) >= 15:
                break
            etype = p.element_type
            if pos_count.get(etype, 0) >= pos_caps.get(etype, 0):
                continue
            if total_cost + p.price > budget + 0.01:
                continue
            chosen.append(p)
            pos_count[etype] += 1
            total_cost += p.price

    return _squad_predicted_points(chosen)


def evaluate(
    matrix: FixtureMatrix,
    squad: list[Player],
    market: list[Player],
    bank: float,
    free_transfers: int,
    available_chips: list[str],
    gameweeks: list[int],
    current_gameweek: int = 17,
) -> ChipDecision:
    """Evaluate chip timing over the lookahead horizon.

    Returns a ChipDecision: {chip, gameweek, why} or HOLD.
    """
    signals = compute_signals(matrix, squad, gameweeks)
    signal_by_gw = {s.gameweek: s for s in signals}

    baseline = _squad_predicted_points(squad)

    best_value = baseline
    best_chip: str | None = None
    best_gw: int | None = None
    best_why = "hold: no chip improves expected value"
    best_uplift = 0.0

    for chip in available_chips:
        for gw in gameweeks:
            sig = signal_by_gw.get(gw)
            if sig is None:
                continue

            scenario_value = baseline
            reason_parts: list[str] = []

            if chip == "Free Hit" and sig.is_blank:
                fh_budget = bank + sum(p.price for p in squad)
                fh_points = _best_fifteen_points_within_budget(market, fh_budget)
                uplift = fh_points - baseline
                scenario_value = baseline + uplift
                reason_parts.append(f"blank gameweek GW{gw}; free hit uplift +{uplift} EP")
            elif chip == "Bench Boost" and sig.is_double and sig.bench_strength >= 8.0:
                scenario_value = baseline + sig.bench_strength
                reason_parts.append(f"double gameweek GW{gw}; bench boost +{sig.bench_strength} EP")
            elif chip == "Triple Captain" and sig.is_double and sig.captain_ceiling >= 6.0:
                scenario_value = baseline + sig.captain_ceiling
                reason_parts.append(
                    f"double gameweek GW{gw}; triple captain +{sig.captain_ceiling} EP"
                )
            elif chip == "Wildcard" and sig.squad_health < 0.6:
                # Wildcard resets the squad: re-solve using the full market pool.
                try:
                    view = SquadView(
                        squad=squad,
                        bank=bank,
                        free_transfers=free_transfers,
                        price_map={p.id: p.price for p in market},
                        gameweek=gw,
                    )
                    from fplbot.agent.optimizer_adapter import Candidates

                    plan = solve_week(view, Candidates(buy=list(market), sell=[]))
                    reset_points = plan.objective
                    uplift = reset_points - baseline
                    scenario_value = baseline + uplift
                    reason_parts.append(f"decayed squad GW{gw}; wildcard reset +{uplift:.1f} EP")
                except Exception:
                    # Solver could not form a valid reset squad; skip WC.
                    continue
            else:
                continue  # signals not favourable for this chip/gameweek

            # Option value: spending this chip now forecloses it later.
            net_value = scenario_value - OPTION_VALUE_PENALTY
            if net_value > best_value + MIN_CHIP_UPLIFT:
                best_value = net_value
                best_chip = chip
                best_gw = gw
                best_uplift = scenario_value - baseline
                future = ", ".join(str(g) for g in gameweeks if g > gw) or "none"
                best_why = (
                    f"{chip} in GW{gw}: "
                    + "; ".join(reason_parts)
                    + f"; net +{best_uplift:.1f} EP after option value"
                )
                best_why += f" (gives up future windows: {future})"

    if best_chip is None:
        return ChipDecision(
            chip=None,
            gameweek=None,
            why=best_why,
            expected_value=baseline,
            baseline_value=baseline,
            uplift=0.0,
            option_value_note="holding all chips for a stronger future window",
        )

    return ChipDecision(
        chip=best_chip,
        gameweek=best_gw,
        why=best_why,
        expected_value=round(best_value, 2),
        baseline_value=round(baseline, 2),
        uplift=round(best_uplift, 2),
        option_value_note="",
    )


@dataclass
class PlanDraft:
    """Combined weekly plan draft: transfers + captain + chip (Day 14).

    Ready for the orchestrator (Day 15) to serialize to plan.json / plan.md.

    ``kind`` distinguishes a substantive plan ("plan") from an idempotent
    skip ("skip"). Skips must never overwrite a previously published plan.
    """

    gameweek: int
    transfers: list = field(default_factory=list)
    captain: object | None = None
    chip: ChipDecision | None = None
    rationale_summary: str = ""
    kind: str = "plan"
    placeholder_squad: bool = False
    squad_source: str = "unknown"
    chips_remaining: list[str] = field(default_factory=list)


def assemble_weekly_plan(
    gameweek: int,
    transfer_decision: object | None = None,
    captain_pick: object | None = None,
    chip_decision: ChipDecision | None = None,
    chips_remaining: list[str] | None = None,
) -> PlanDraft:
    """Assemble a combined weekly plan draft from component decisions."""
    parts = []
    if transfer_decision is not None:
        parts.append(
            transfer_decision.reason
            if hasattr(transfer_decision, "reason")
            else str(transfer_decision)
        )
    if captain_pick is not None:
        parts.append(
            captain_pick.rationale if hasattr(captain_pick, "rationale") else str(captain_pick)
        )
    if chip_decision is not None:
        parts.append(chip_decision.why)
    summary = " | ".join(parts) if parts else "No recommendations this gameweek."
    return PlanDraft(
        gameweek=gameweek,
        transfers=getattr(transfer_decision, "transfers", []) or [],
        captain=captain_pick,
        chip=chip_decision,
        rationale_summary=summary,
        chips_remaining=chips_remaining or [],
    )
