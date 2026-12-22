"""Weekly transfer recommendation engine.

Given the user's current squad and the multi-GW optimization plan,
recommends specific transfers (player out → player in) with:
  - Transfer cost analysis (-4 points per transfer beyond free allowance)
  - Expected point gain from each transfer
  - Chip interaction (wildcard, free hit)
  - Fixture difficulty context
"""

from __future__ import annotations

from dataclasses import dataclass

from fplbot.core.models import Player
from fplbot.data.fetcher import fetch_players
from fplbot.optimize.multi_gw import solve_multi_gameweek, ALL_CHIPS


@dataclass
class TransferRecommendation:
    """A single recommended transfer."""

    gameweek: int
    player_out: Player
    player_in: Player
    cost_delta: float  # price_in - price_out (can be negative = save ITB)
    expected_point_gain: float  # net xP gain after -4 transfer cost
    transfer_cost: int  # 0 if free, 4 if paid
    reason: str
    chip_used: str | None = None  # "wildcard" if this transfer is part of wildcard


@dataclass
class TransferPlanResult:
    """Full transfer plan across a horizon."""

    gameweeks: list[int]
    total_expected_points: float
    total_transfer_cost: int  # points deducted for paid transfers
    recommendations: list[TransferRecommendation]
    chips_used: dict[str, int]
    squad_after: list[Player]  # final squad after all transfers


def recommend_transfers(
    current_squad: list[Player],
    horizon: int = 3,
    budget: float = 100.0,
    available_chips: list[str] | None = None,
    players: list[Player] | None = None,
    max_transfers: int = 2,
    use_ml: bool = False,
) -> TransferPlanResult:
    """Recommend transfers for the upcoming horizon.

    Uses the multi-GW optimizer to find the optimal squad trajectory,
    then extracts the specific transfers needed between adjacent gameweeks.

    Parameters
    ----------
    current_squad : list[Player]
        The user's current 15-man squad.
    horizon : int
        Number of gameweeks to plan ahead.
    budget : float
        Starting squad budget in millions.
    available_chips : list[str], optional
        Chips still available.
    players : list[Player], optional
        Pre-fetched player pool.
    max_transfers : int
        Maximum number of transfers to recommend per GW.
    use_ml : bool
        Use ML predictions instead of FPL ep_next.

    Returns
    -------
    TransferPlanResult
    """
    if available_chips is None:
        available_chips = list(ALL_CHIPS)

    if players is None:
        players = fetch_players()

    # Run multi-GW optimization starting from current squad
    result = solve_multi_gameweek(
        horizon=horizon,
        budget=budget,
        current_squad=current_squad,
        available_chips=available_chips,
        players=players,
        use_ml=use_ml,
    )

    # Extract transfer recommendations from the plan
    recommendations: list[TransferRecommendation] = []
    prev_squad_ids = {p.id for p in current_squad}

    for plan in result.horizon:
        current_ids = prev_squad_ids
        next_ids = {p.id for p in plan.squad}

        player_lookup = {p.id: p for p in players}

        out_ids = current_ids - next_ids
        in_ids = next_ids - current_ids

        # Match transfers: pair each out with an in based on position
        out_players = sorted(
            [player_lookup[pid] for pid in out_ids if pid in player_lookup],
            key=lambda p: (p.position, -p.ep_next or 0),
        )
        in_players = sorted(
            [player_lookup[pid] for pid in in_ids if pid in player_lookup],
            key=lambda p: (p.position, -(p.ep_next or 0)),
            reverse=True,
        )

        n_transfers = min(len(out_players), len(in_players), max_transfers)

        for i in range(n_transfers):
            p_out = out_players[i]
            p_in = in_players[i]

            cost_delta = p_in.price - p_out.price

            # Calculate expected point gain
            out_xp = p_out.ep_next or 0
            in_xp = p_in.ep_next or 0
            xp_gain = in_xp - out_xp

            # Transfer cost: 4 points if beyond free allowance
            # Simplified: charge 4 points per transfer (conservative)
            transfer_cost = 4
            net_gain = xp_gain - transfer_cost

            reason = build_transfer_reason(p_out, p_in, xp_gain, cost_delta)

            recommendations.append(
                TransferRecommendation(
                    gameweek=plan.gameweek,
                    player_out=p_out,
                    player_in=p_in,
                    cost_delta=cost_delta,
                    expected_point_gain=net_gain,
                    transfer_cost=transfer_cost,
                    reason=reason,
                    chip_used=plan.chip,
                )
            )

        prev_squad_ids = next_ids

    return TransferPlanResult(
        gameweeks=[p.gameweek for p in result.horizon],
        total_expected_points=result.total_expected_points,
        total_transfer_cost=result.total_transfer_cost_points,
        recommendations=recommendations,
        chips_used=result.chips_used,
        squad_after=result.horizon[-1].squad if result.horizon else current_squad,
    )


def build_transfer_reason(
    player_out: Player,
    player_in: Player,
    xp_gain: float,
    cost_delta: float,
) -> str:
    """Build a human-readable reason for a transfer."""
    reasons = []

    if xp_gain > 1.0:
        reasons.append(f"significant xP upgrade ({xp_gain:+.1f})")
    elif xp_gain > 0:
        reasons.append(f"modest xP upgrade ({xp_gain:+.1f})")
    elif xp_gain > -0.5:
        reasons.append("similar xP, better fixtures/value")
    else:
        reasons.append("defensive transfer (protect xP)")

    if cost_delta < 0:
        reasons.append(f"frees up £{abs(cost_delta):.1f}m ITB")
    elif cost_delta > 0:
        reasons.append(f"costs £{cost_delta:.1f}m more")

    # Fixture context
    if hasattr(player_in, "team_name") and player_in.team_name:
        reasons.append(f"{player_in.team_name} fixtures")

    return "; ".join(reasons)


def get_transfer_summary(result: TransferPlanResult) -> str:
    """Format a human-readable transfer summary."""
    lines = []
    lines.append(f"Total expected points: {result.total_expected_points:.1f}")
    lines.append(f"Transfer cost: {result.total_transfer_cost} points")
    if result.chips_used:
        chips_str = ", ".join(f"{k}×{v}" for k, v in result.chips_used.items())
        lines.append(f"Chips: {chips_str}")
    lines.append("")

    for rec in result.recommendations:
        arrow = "→"
        lines.append(
            f"GW{rec.gameweek}: {rec.player_out.web_name} {arrow} {rec.player_in.web_name}"
        )
        lines.append(
            f"  {rec.reason} | Net xP: {rec.expected_point_gain:+.1f} | "
            f"Cost: £{rec.cost_delta:+.1f}m | Transfer cost: {-rec.transfer_cost}pts"
        )

    return "\n".join(lines)


__all__ = [
    "recommend_transfers",
    "TransferRecommendation",
    "TransferPlanResult",
    "get_transfer_summary",
]
