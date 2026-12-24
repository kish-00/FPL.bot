"""Transfers + optimizer together (Day 11, PM).

Wires the transfer candidate engine (Day 10) into the optimizer adapter
(Day 7) and applies hit economics:

- Build the solver's buy/sell universes from the agent's shortlists.
- Let the MILP choose the best one-or-two-move combination — or nothing.
- A -4 point hit is recommended only when the expected gain over the next
  2 gameweeks clears the configured threshold; otherwise the agent HOLDs.
- A forced transfer (an injured/non-playing starter) bypasses the threshold.

Result is a TransferDecision: HOLD or a concrete transfer set with costs,
hit cost, and reasons.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from fplbot.agent.fixtures import FixtureMatrix
from fplbot.agent.optimizer_adapter import (
    Candidates,
    Plan,
    SquadView,
    Transfer,
    solve_week,
)
from fplbot.agent.transfer_agent import Candidate, _load_weights
from fplbot.core.models import Player

WEIGHTS_DEFAULT = Path("fplbot/config/transfer_weights.yaml")


@dataclass
class TransferDecision:
    """Outcome of the transfer + optimizer step."""

    action: str  # "HOLD" or "TRANSFER"
    transfers: list[Transfer] = field(default_factory=list)
    plan: Plan | None = None
    hit_cost: int = 0
    expected_gain_2gw: float = 0.0
    reason: str = ""


def _expected_gain_2gw(transfers: list[Transfer]) -> float:
    """Approximate 2-gameweek expected-points gain from a transfer set."""
    gain = 0.0
    for t in transfers:
        gain += (t.player_in.ep_next - t.player_out.ep_next) * 2.0
    return round(gain, 2)


def _is_forced(out_player: Player) -> bool:
    """A transfer is forced when the outgoing player is unlikely to play."""
    if (
        out_player.chance_of_playing_next_round is not None
        and out_player.chance_of_playing_next_round < 50
    ):
        return True
    news = (out_player.news or "").lower()
    return any(k in news for k in ("inj", "doubt", "susp"))


def plan_transfers(
    squad: list[Player],
    bank: float,
    free_transfers: int,
    sells: list[Candidate],
    buys: list[Candidate],
    matrix: FixtureMatrix,
    gameweek: int = 17,
    weights_path: Path = WEIGHTS_DEFAULT,
) -> TransferDecision:
    """Decide hold vs. transfer set using the optimizer + hit economics.

    Args:
        squad: Current 15-man squad (with prices).
        bank: Cash available (£m).
        free_transfers: Transfers available before a -4pt hit applies.
        sells: Ranked sell candidates from the transfer engine.
        buys: Ranked buy candidates from the transfer engine.
        matrix: FixtureMatrix for difficulty context.
        gameweek: Target gameweek.
        weights_path: Path to transfer_weights.yaml (testing override).

    Returns:
        TransferDecision with action HOLD or TRANSFER.
    """
    weights = _load_weights(weights_path)
    hit_threshold = weights.get("hit", {}).get("gain_threshold", 3.0)

    # Build candidate pools for the adapter (agent narrows; solver decides).
    sell_players = [c.player for c in sells]
    buy_players = [c.player for c in buys]
    candidates = Candidates(buy=buy_players, sell=sell_players)

    view = SquadView(
        squad=squad,
        bank=bank,
        free_transfers=free_transfers,
        price_map={p.id: p.price for p in squad + buy_players},
        gameweek=gameweek,
    )

    try:
        plan = solve_week(view, candidates)
    except Exception:
        # Solver could not form a valid squad (e.g. invalid placeholder
        # formation); fall back to HOLD rather than crashing the agent.
        return TransferDecision(
            action="HOLD",
            transfers=[],
            plan=None,
            hit_cost=0,
            expected_gain_2gw=0.0,
            reason="hold: solver could not form a valid squad",
        )

    transfers_out_ids = {p.id for p in squad} - {p.id for p in plan.squad_15}
    forced_out = [p for p in squad if p.id in transfers_out_ids and _is_forced(p)]

    # Forced override: an injured/non-playing sell candidate must be replaced
    # even when the solver is indifferent (tied objective). Pick the best
    # same-position, affordable buy candidate as the replacement.
    forced_sells = [c for c in sells if _is_forced(c.player)]
    buy_by_position: dict[str, list[Candidate]] = {}
    for c in buys:
        buy_by_position.setdefault(c.position, []).append(c)

    override_transfer: Transfer | None = None
    if forced_sells and not forced_out:
        fs = forced_sells[0]  # replace the most urgent forced sell
        replacements = buy_by_position.get(fs.player.position, [])
        # affordable: price <= bank + sale value of the forced sell
        cap = bank + fs.player.price
        repl = next((c for c in replacements if c.price <= cap), None)
        if repl is not None:
            override_transfer = Transfer(
                player_out=fs.player,
                player_in=repl.player,
                cost_delta=repl.player.price - fs.player.price,
            )

    # Combine solver plan with forced override.
    if override_transfer is not None:
        final_transfers = [override_transfer]
        expected_gain = _expected_gain_2gw(final_transfers)
        n_out = 1
        hit_cost = max(0, n_out - free_transfers) * 4
        reason = (
            f"1 transfer(s); -{hit_cost}pt hit" if hit_cost else "1 transfer(s)"
        )
        reason += "; forced: starter unavailable"
        return TransferDecision(
            action="TRANSFER",
            transfers=final_transfers,
            plan=plan,
            hit_cost=hit_cost,
            expected_gain_2gw=expected_gain,
            reason=reason,
        )

    expected_gain = _expected_gain_2gw(plan.transfers)
    n_out = len(transfers_out_ids)
    hit_cost = max(0, n_out - free_transfers) * 4

    # Decision: transfer only if forced (outgoing starter unavailable) or
    # expected gain clears the configured threshold.
    if plan.transfers and (forced_out or expected_gain >= hit_threshold):
        reason_parts = [f"{len(plan.transfers)} transfer(s)"]
        if hit_cost:
            reason_parts.append(f"-{hit_cost}pt hit")
        if forced_out:
            reason_parts.append("forced: starter unavailable")
        else:
            reason_parts.append(f"expected +{expected_gain} EP over 2 GWs")
        reason = "; ".join(reason_parts)
        return TransferDecision(
            action="TRANSFER",
            transfers=plan.transfers,
            plan=plan,
            hit_cost=hit_cost,
            expected_gain_2gw=expected_gain,
            reason=reason,
        )

    # HOLD: no change justified.
    hold_reason = (
        f"hold (expected +{expected_gain} EP over 2 GWs, "
        f"below {hit_threshold}pt threshold)"
    )
    if forced_sells and not override_transfer:
        hold_reason = "hold: forced starter unavailable but no affordable replacement"
    return TransferDecision(
        action="HOLD",
        transfers=[],
        plan=plan,
        hit_cost=0,
        expected_gain_2gw=expected_gain,
        reason=hold_reason,
    )
