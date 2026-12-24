"""Tests for the draft optimizer."""

from __future__ import annotations

from fplbot.core.models import Player
from fplbot.draft import (
    DraftState,
    recommend_draft_pick,
    simulate_draft,
)


def _make_players(n_per_pos: int = 10) -> list[Player]:
    """Generate a synthetic player pool."""
    players: list[Player] = []
    pid = 1
    for pos, etype in [("GK", 1), ("DEF", 2), ("MID", 3), ("FWD", 4)]:
        for i in range(n_per_pos):
            players.append(
                Player(
                    id=pid,
                    web_name=f"{pos}{i}",
                    first_name=pos,
                    last_name=str(i),
                    team_name=f"Team{i % 8}",
                    position=pos,  # type: ignore[arg-type]
                    price=4.0 + (i * 0.5),
                    now_cost=int((4.0 + i * 0.5) * 10),
                    element_type=etype,
                    team_id=i % 8,
                    ep_next=1.0 + (i * 0.5),
                    form=2.0,
                    selected_by_percent=5.0,
                )
            )
            pid += 1
    return players


def test_recommend_pick_returns_recommendation() -> None:
    players = _make_players()
    state = DraftState(total_teams=10, my_team_id=1)

    rec = recommend_draft_pick(state, players)

    assert rec is not None
    assert rec.player.id > 0
    assert rec.urgency in ("high", "medium", "low")
    assert rec.position_need in ("critical", "moderate", "low", "none")
    assert isinstance(rec.reason, str)


def test_recommend_pick_excludes_drafted() -> None:
    players = _make_players()
    state = DraftState(total_teams=10, my_team_id=1)
    state.drafted_ids = {p.id for p in players[:20]}

    rec = recommend_draft_pick(state, players)

    assert rec is not None
    assert rec.player.id not in state.drafted_ids


def test_recommend_pick_prefers_needed_gk() -> None:
    players = _make_players()
    state = DraftState(total_teams=10, my_team_id=1)

    rec = recommend_draft_pick(state, players)

    # With an empty roster, a GK recommendation should be urgent
    assert rec is not None
    if rec.player.position == "GK":
        assert rec.urgency == "high"


def test_recommend_pick_empty_pool() -> None:
    state = DraftState(total_teams=10, my_team_id=1)
    rec = recommend_draft_pick(state, [])
    assert rec is None


def test_simulate_draft_fills_rosters() -> None:
    players = _make_players(n_per_pos=10)  # 40 players
    state = DraftState(total_teams=4, my_team_id=2)

    picks = simulate_draft(state, players, n_rounds=5)

    # 4 teams × 5 rounds = 20 picks
    assert len(picks) == 20
    # No player drafted twice
    drafted = [p["player_id"] for p in picks]
    assert len(drafted) == len(set(drafted))
    # My picks are marked
    my_picks = [p for p in picks if p["is_my_pick"]]
    assert len(my_picks) == 5


def test_simulate_draft_snake_order() -> None:
    players = _make_players(n_per_pos=10)
    state = DraftState(total_teams=4, my_team_id=1)

    picks = simulate_draft(state, players, n_rounds=2)

    # Round 1: teams 1,2,3,4; Round 2 (snake): 4,3,2,1
    round1 = [p["team_id"] for p in picks if p["round"] == 1]
    round2 = [p["team_id"] for p in picks if p["round"] == 2]
    assert round1 == [1, 2, 3, 4]
    assert round2 == [4, 3, 2, 1]
