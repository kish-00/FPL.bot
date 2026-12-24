"""Tests for transfers + optimizer together (Day 11).

Covers both hit-economics regimes: HOLD (no candidate clears threshold)
and TRANSFER (forced upgrade / gain clears threshold). Frozen snapshots
only — no network. Uses a valid 15-man squad (2-5-5-3, max 3 per team).
"""

from __future__ import annotations

from fplbot.agent.fixtures import FixtureMatrix
from fplbot.agent.transfer_agent import Candidate
from fplbot.agent.transfer_plan import plan_transfers
from fplbot.core.models import Fixture, Player


def _p(
    pid: int,
    name: str,
    position: str,
    price: float,
    team: int,
    form: float = 3.0,
    ep: float = 4.0,
    minutes: int = 450,
    cop: int = 100,
    news: str = "",
) -> Player:
    et = {"GK": 1, "DEF": 2, "MID": 3, "FWD": 4}[position]
    return Player(
        id=pid,
        web_name=name,
        first_name=name,
        last_name="X",
        team_name=f"Team {team}",
        position=position,  # type: ignore[arg-type]
        price=price,
        now_cost=int(price * 10),
        element_type=et,
        team_id=team,
        ep_next=ep,
        form=form,
        minutes=minutes,
        chance_of_playing_next_round=cop,
        news=news,
    )


# --- Valid 15-man squad (2 GK, 5 DEF, 5 MID, 3 FWD; max 3 per team) -----
SQUAD = [
    # GK
    _p(1, "GK1", "GK", 5.0, 1, ep=4.0),
    _p(2, "GK2", "GK", 4.5, 2, ep=3.5),
    # DEF
    _p(3, "D1", "DEF", 5.0, 3, ep=4.0),
    _p(4, "D2", "DEF", 5.0, 4, ep=4.0),
    _p(5, "D3", "DEF", 5.0, 5, ep=4.0),
    _p(6, "D4", "DEF", 4.5, 6, ep=3.0),
    _p(7, "D5", "DEF", 4.5, 7, ep=3.0),
    # MID
    _p(8, "KeepMid", "MID", 8.0, 1, ep=5.0),   # to keep
    _p(9, "DropMid", "MID", 7.0, 2, ep=1.0),   # to sell (fit)
    _p(10, "M3", "MID", 6.0, 3, ep=3.0),
    _p(11, "M4", "MID", 5.5, 4, ep=3.0),
    _p(12, "M5", "MID", 5.0, 5, ep=3.0),
    # FWD
    _p(13, "F1", "FWD", 9.0, 6, ep=5.0),
    _p(14, "F2", "FWD", 8.0, 7, ep=5.0),
    _p(15, "F3", "FWD", 7.0, 8, ep=4.0),
]

# --- Market candidates --------------------------------------------------
MARKET = [
    _p(16, "Upgrade", "MID", 7.0, 1, ep=6.0),        # clear upgrade over DropMid
    _p(17, "Marginal", "MID", 6.0, 3, ep=1.5),       # small gain over DropMid
    _p(18, "Injured", "FWD", 10.0, 2, ep=6.0, cop=30, news="Injured - ankle"),
]

FIXTURES = [
    Fixture(id=1, gameweek=18, team_h=1, team_a=2, difficulty_h=2, difficulty_a=4),
    Fixture(id=2, gameweek=19, team_h=1, team_a=3, difficulty_h=3, difficulty_a=3),
    Fixture(id=3, gameweek=20, team_h=4, team_a=1, difficulty_h=3, difficulty_a=2),
]


def _cand(player: Player) -> Candidate:
    return Candidate(
        player=player,
        score=1.0,
        position=player.position,
        price=player.price,
        form=player.form,
        rationale="test",
    )


def _squad_with(pid: int, **updates) -> list[Player]:
    """Return SQUAD with player `pid` replaced by an updated copy."""
    out = []
    for p in SQUAD:
        if p.id == pid:
            out.append(p.model_copy(update=updates))  # type: ignore[attr-defined]
        else:
            out.append(p)
    return out


def test_hold_when_gain_below_threshold() -> None:
    # Marginal (ep 1.5 vs DropMid ep 1.0): gain ~1 EP over 2 GWs, below
    # the 3.0 EP threshold -> HOLD.
    decision = plan_transfers(
        squad=SQUAD, bank=2.0, free_transfers=2,
        sells=[_cand(SQUAD[8])], buys=[_cand(MARKET[1])],
        matrix=FixtureMatrix(FIXTURES),
    )
    assert decision.action == "HOLD", decision.reason
    assert decision.transfers == []


def test_transfer_when_gain_clears_threshold() -> None:
    # Upgrade (ep 6.0) is clearly better than the benched options; the
    # solver brings him in and expected gain clears the 3.0 EP threshold
    # -> TRANSFER. We assert on the incoming player and the decision, not
    # on which benched player the solver arbitrarily drops (tied objective).
    decision = plan_transfers(
        squad=SQUAD, bank=2.0, free_transfers=2,
        sells=[_cand(SQUAD[8])], buys=[_cand(MARKET[0])],
        matrix=FixtureMatrix(FIXTURES),
    )
    assert decision.action == "TRANSFER", decision.reason
    assert len(decision.transfers) == 1
    assert decision.transfers[0].player_in.web_name == "Upgrade"
    assert decision.expected_gain_2gw > 0


def test_forced_transfer_bypasses_threshold() -> None:
    # DropMid injured (cop 30) -> forced; Marginal swap is recommended
    # because the starter is unavailable, even though gain is small.
    squad = _squad_with(9, cop=30, news="Injured - ankle")
    decision = plan_transfers(
        squad=squad, bank=2.0, free_transfers=2,
        sells=[_cand(squad[8])], buys=[_cand(MARKET[1])],
        matrix=FixtureMatrix(FIXTURES),
    )
    assert decision.action == "TRANSFER", decision.reason
    assert "forced" in decision.reason


def test_hit_cost_applied_beyond_free_transfers() -> None:
    # One transfer with free_transfers=0 -> -4pt hit; gain clears threshold.
    decision = plan_transfers(
        squad=SQUAD, bank=2.0, free_transfers=0,
        sells=[_cand(SQUAD[8])], buys=[_cand(MARKET[0])],
        matrix=FixtureMatrix(FIXTURES),
    )
    assert decision.action == "TRANSFER"
    assert decision.hit_cost == 4
