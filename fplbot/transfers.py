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
from fplbot.optimize.multi_gw import ALL_CHIPS, solve_multi_gameweek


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
    free_transfers: int = 1,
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
    free_transfers : int
        Free transfers available in the first gameweek of the horizon (0, 1
        or 2). Passed to the solver as ``starting_ft`` so banked transfers
        are modelled instead of assumed to be 1. The extraction below rolls
        the allowance forward the same way the solver does: unused transfers
        bank (capped at two) plus one new per gameweek.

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
        starting_ft=free_transfers,
    )

    # Extract transfer recommendations from the plan
    recommendations: list[TransferRecommendation] = []
    prev_squad_ids = {p.id for p in current_squad}
    player_lookup = {p.id: p for p in players}
    picks_per_gw: dict[int, int] = {}

    # Free transfers roll forward exactly like the solver models them: the
    # first gameweek starts with ``free_transfers``, every unused allowance
    # banks (capped at two) plus the next GW's grant of one.
    ft_available = free_transfers

    for plan in result.horizon:
        current_ids = prev_squad_ids
        next_ids = {p.id for p in plan.squad}

        out_ids = current_ids - next_ids
        in_ids = next_ids - current_ids

        out_players = [player_lookup[pid] for pid in out_ids if pid in player_lookup]
        in_players = [player_lookup[pid] for pid in in_ids if pid in player_lookup]

        # Position-aware greedy matching: for each departing player, pick the
        # incoming player that maximises xP gain, preferring the same position.
        available_ins = list(in_players)
        # Match the biggest losses first (lowest xP out).
        out_players.sort(key=lambda p: p.ep_next or 0)

        for p_out in out_players:
            if not available_ins or picks_per_gw.get(plan.gameweek, 0) >= max_transfers:
                break

            same_pos = [p for p in available_ins if p.position == p_out.position]
            candidates = same_pos or available_ins
            p_in = max(
                candidates,
                key=lambda p: (p.ep_next or 0) - (p_out.ep_next or 0),
            )
            available_ins.remove(p_in)

            cost_delta = p_in.price - p_out.price
            xp_gain = (p_in.ep_next or 0) - (p_out.ep_next or 0)

            # Transfers within this gameweek's free allowance cost nothing;
            # extras cost 4 pts. The allowance is the rolling carryover, not
            # the starting count re-applied every gameweek.
            n_done = picks_per_gw.get(plan.gameweek, 0)
            transfer_cost = 0 if n_done < ft_available else 4
            net_gain = xp_gain - transfer_cost

            # Skip transfers that lose points after the hit.
            if net_gain <= 0:
                continue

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
            picks_per_gw[plan.gameweek] = n_done + 1

        made = len(plan.transfers_in)
        ft_available = min(2, max(0, ft_available - made) + 1)
        prev_squad_ids = next_ids

    return TransferPlanResult(
        gameweeks=[p.gameweek for p in result.horizon],
        total_expected_points=result.total_expected_points,
        total_transfer_cost=sum(r.transfer_cost for r in recommendations),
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
