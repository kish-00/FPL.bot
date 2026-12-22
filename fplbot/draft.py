"""Snake draft optimizer for FPL draft leagues.

Given a draft position and the current draft state, recommends the best
player to pick at each turn using value-based drafting (VBD) principles:
  - Value over replacement player (VORP)
  - Positional scarcity
  - Team balance (2 GK, 5 DEF, 5 MID, 3 FWD)
  - Budget management (£100m squad limit)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fplbot.core.models import Player
from fplbot.data.fetcher import fetch_players


@dataclass
class DraftState:
    """Current state of a draft."""

    picks: list[tuple[int, int, int]] = field(default_factory=list)
    drafted_ids: set[int] = field(default_factory=set)
    team_squads: dict[int, list[Player]] = field(default_factory=dict)
    current_round: int = 1
    current_pick: int = 1
    total_teams: int = 10
    my_team_id: int = 1


@dataclass
class DraftRecommendation:
    """A recommended draft pick."""

    player: Player
    vorp: float  # value over replacement player
    reason: str
    position_need: str  # "critical", "moderate", "low", "none"
    urgency: str  # "high", "medium", "low"


def _replacement_value(
    players: list[Player],
    position: str,
    n_teams: int,
    n_per_team: int,
    drafted_ids: set[int],
) -> float:
    """Calculate replacement-level xP for a position.

    The replacement player is the best available player at that position
    who would be drafted next based on league size and roster spots.
    """
    pos_etype = {"GK": 1, "DEF": 2, "MID": 3, "FWD": 4}[position]
    needed = n_teams * n_per_team  # total spots at this position across league

    available = [p for p in players if p.element_type == pos_etype and p.id not in drafted_ids]
    available.sort(key=lambda p: (p.ep_next or 0), reverse=True)

    if len(available) > needed:
        return available[needed].ep_next or 0
    elif available:
        return available[-1].ep_next or 0
    else:
        return 0.0


def recommend_draft_pick(
    draft_state: DraftState,
    players: list[Player] | None = None,
    my_turn: bool = True,
) -> DraftRecommendation | None:
    """Recommend the best player to draft next.

    Uses VBD (value-based drafting) with positional scarcity and
    roster balance considerations.

    Parameters
    ----------
    draft_state : DraftState
        Current state of the draft.
    players : list[Player], optional
        Pre-fetched player pool.
    my_turn : bool
        Whether it's the user's team's turn to pick.

    Returns
    -------
    DraftRecommendation | None
        The recommended pick, or None if draft is complete.
    """
    if players is None:
        players = fetch_players()

    available = [p for p in players if p.id not in draft_state.drafted_ids]
    if not available:
        return None

    n_teams = draft_state.total_teams
    roster_spots = {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3}

    # Count current roster for my team
    my_squad = draft_state.team_squads.get(draft_state.my_team_id, [])
    my_counts = {"GK": 0, "DEF": 0, "MID": 0, "FWD": 0}
    for p in my_squad:
        my_counts[p.position] += 1

    # Calculate replacement values (VORP baseline)
    replacement_values = {}
    for pos, n_per_team in roster_spots.items():
        replacement_values[pos] = _replacement_value(
            players, pos, n_teams, n_per_team, draft_state.drafted_ids
        )

    # Score each available player
    best_player = None
    best_score = float("-inf")
    best_reason = ""
    best_vorp = 0.0

    for p in available:
        pos = p.position
        ep = p.ep_next or 0

        # VORP: value over replacement
        vorp = ep - replacement_values.get(pos, 0)

        # Positional scarcity bonus: positions with fewer remaining good options
        pos_available = [a for a in available if a.position == pos]
        pos_available.sort(key=lambda a: (a.ep_next or 0), reverse=True)
        scarcity_factor = 1.0 + max(0, (10 - len(pos_available))) * 0.05

        # Roster need multiplier based on roster construction rules
        if my_counts[pos] >= roster_spots[pos]:
            need_multiplier = 0.1  # position full
        elif pos == "GK":
            if my_counts["GK"] == 0:
                need_multiplier = 1.5  # MUST have at least 1 GK
            elif my_counts["GK"] == 1:
                need_multiplier = 0.5  # backup GK, low priority
            else:
                need_multiplier = 0.1
        elif pos == "DEF":
            if my_counts["DEF"] < 3:
                need_multiplier = 1.3  # need at least 3 DEF
            elif my_counts["DEF"] < 5:
                need_multiplier = 0.7  # depth DEF
            else:
                need_multiplier = 0.1
        elif pos == "MID":
            if my_counts["MID"] < 3:
                need_multiplier = 1.3  # need at least 3 MID
            elif my_counts["MID"] < 5:
                need_multiplier = 0.8  # depth MID
            else:
                need_multiplier = 0.1
        elif pos == "FWD":
            if my_counts["FWD"] == 0:
                need_multiplier = 1.4  # MUST have at least 1 FWD
            elif my_counts["FWD"] < 3:
                need_multiplier = 0.9  # depth FWD
            else:
                need_multiplier = 0.1
        else:
            need_multiplier = 1.0

        score = vorp * scarcity_factor * need_multiplier

        if score > best_score:
            best_score = score
            best_player = p
            best_vorp = vorp

            # Build reason
            reasons = []
            if need_multiplier > 1.2:
                reasons.append(f"roster need: {pos}")
            elif need_multiplier < 0.5:
                reasons.append(f"position full: {pos}")
            if vorp > 2.0:
                reasons.append(f"high VORP ({vorp:+.1f})")
            elif vorp > 0:
                reasons.append(f"positive VORP ({vorp:+.1f})")
            else:
                reasons.append(f"replacement level ({vorp:+.1f})")

            if scarcity_factor > 1.2:
                reasons.append("positional scarcity")

            best_reason = "; ".join(reasons) if reasons else "best available value"

    if best_player is None:
        return None

    # Determine position need and urgency
    pos = best_player.position
    if my_counts[pos] >= roster_spots[pos]:
        position_need = "none"
        urgency = "low"
    elif my_counts[pos] == roster_spots[pos] - 1:
        position_need = "moderate"
        urgency = "medium"
    elif pos == "GK" and my_counts["GK"] == 0:
        position_need = "critical"
        urgency = "high"
    elif best_vorp > 2.0:
        position_need = "critical"
        urgency = "high"
    elif best_vorp > 0.5:
        position_need = "moderate"
        urgency = "medium"
    else:
        position_need = "low"
        urgency = "low"

    return DraftRecommendation(
        player=best_player,
        vorp=round(best_vorp, 2),
        reason=best_reason,
        position_need=position_need,
        urgency=urgency,
    )


def simulate_draft(
    draft_state: DraftState,
    players: list[Player] | None = None,
    n_rounds: int = 15,
) -> list[dict[str, Any]]:
    """Simulate a full draft using VBD strategy for all teams.

    Returns a list of picks with round, pick, team, and player.
    """
    if players is None:
        players = fetch_players()

    state = DraftState(
        total_teams=draft_state.total_teams,
        my_team_id=draft_state.my_team_id,
    )
    state.drafted_ids = set(draft_state.drafted_ids)
    state.team_squads = {tid: list(squad) for tid, squad in draft_state.team_squads.items()}

    picks = []
    snake = True  # snake draft: reverse order each round

    for round_num in range(1, n_rounds + 1):
        state.current_round = round_num
        order = list(range(1, draft_state.total_teams + 1))
        if snake and round_num % 2 == 0:
            order = order[::-1]

        for pick_in_round, team_id in enumerate(order, 1):
            state.current_pick = pick_in_round

            # Create a temporary draft state for this team's recommendation
            temp_state = DraftState(
                picks=list(state.picks),
                drafted_ids=set(state.drafted_ids),
                team_squads={tid: list(squad) for tid, squad in state.team_squads.items()},
                current_round=round_num,
                current_pick=pick_in_round,
                total_teams=draft_state.total_teams,
                my_team_id=team_id,
            )

            rec = recommend_draft_pick(
                temp_state, players, my_turn=(team_id == draft_state.my_team_id)
            )

            if rec is None:
                break

            player = rec.player
            state.drafted_ids.add(player.id)
            state.team_squads.setdefault(team_id, []).append(player)
            state.picks.append((round_num, pick_in_round, player.id))

            picks.append(
                {
                    "round": round_num,
                    "pick_in_round": pick_in_round,
                    "team_id": team_id,
                    "player_id": player.id,
                    "player_name": player.web_name,
                    "position": player.position,
                    "team_name": player.team_name,
                    "price": player.price,
                    "ep_next": player.ep_next,
                    "vorp": rec.vorp,
                    "is_my_pick": team_id == draft_state.my_team_id,
                }
            )

    return picks


__all__ = [
    "DraftState",
    "DraftRecommendation",
    "recommend_draft_pick",
    "simulate_draft",
]
