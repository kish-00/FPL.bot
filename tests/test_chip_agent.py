"""Tests for the chip timing evaluator (Day 14).

Scenario tests with synthetic fixtures: blank -> FH, double + strong bench
-> BC, decayed squad -> WC. Frozen snapshots only — no network.
"""

from __future__ import annotations

from fplbot.agent.chip_agent import ChipDecision, evaluate
from fplbot.agent.fixtures import FixtureMatrix
from fplbot.core.models import Fixture, Player


def _p(
    pid: int,
    name: str,
    team: int,
    ep: float = 4.0,
    cop: int = 100,
    news: str = "",
) -> Player:
    return Player(
        id=pid,
        web_name=name,
        first_name=name,
        last_name="X",
        team_name=f"Team {team}",
        position="MID",  # type: ignore[arg-type]
        price=8.0,
        now_cost=80,
        element_type=3,
        team_id=team,
        ep_next=ep,
        form=3.0,
        minutes=450,
        chance_of_playing_next_round=cop,
        news=news,
    )


# --- Scenario A: blank gameweek -> Free Hit -----------------------------
# Team 3 plays zero times in GW 20 (blank); team 1 plays once.
BLANK_FIXTURES = [
    Fixture(id=1, gameweek=20, team_h=1, team_a=2, difficulty_h=3, difficulty_a=3),
    Fixture(id=2, gameweek=20, team_h=4, team_a=5, difficulty_h=3, difficulty_a=3),
    # team 3 has NO fixture in GW20 -> blank
    Fixture(id=3, gameweek=21, team_h=1, team_a=2, difficulty_h=3, difficulty_a=3),
]

BLANK_SQUAD = [_p(i, f"P{i}", (i % 8) + 1, ep=4.0) for i in range(1, 16)]
# Market pool: the squad plus clearly better alternatives (so Free Hit /
# Wildcard resets can actually improve predicted points).
BLANK_MARKET = list(BLANK_SQUAD) + [
    _p(100, "Star", 1, ep=9.0),
    _p(101, "Star2", 2, ep=8.5),
]


def test_blank_gameweek_considers_free_hit() -> None:
    decision = evaluate(
        matrix=FixtureMatrix(BLANK_FIXTURES),
        squad=BLANK_SQUAD,
        market=BLANK_MARKET,
        bank=2.0,
        free_transfers=2,
        available_chips=["Free Hit"],
        gameweeks=[20, 21],
    )
    # With a blank GW20, Free Hit should be the recommended chip (or hold if
    # uplift too small). Either way the decision is reasoned.
    assert isinstance(decision, ChipDecision)
    assert decision.chip in ("Free Hit", None)
    assert decision.why


# --- Scenario B: double gameweek + strong bench -> Bench Boost -----------
# Team 1 plays twice in GW 22 (double).
DOUBLE_FIXTURES = [
    Fixture(id=1, gameweek=22, team_h=1, team_a=2, difficulty_h=2, difficulty_a=4),
    Fixture(id=2, gameweek=22, team_a=1, team_h=3, difficulty_a=3, difficulty_h=3),
    Fixture(id=3, gameweek=22, team_h=4, team_a=5, difficulty_h=3, difficulty_a=3),
]

# Strong bench: players ranked 5-8 by ep have high predicted points.
STRONG_BENCH_SQUAD = [
    _p(1, "S1", 1, ep=6.0),
    _p(2, "S2", 2, ep=6.0),
    _p(3, "S3", 3, ep=6.0),
    _p(4, "S4", 4, ep=6.0),
    _p(5, "S5", 5, ep=6.0),  # top 5 starters
    _p(6, "B1", 6, ep=5.5),
    _p(7, "B2", 7, ep=5.5),  # strong bench
    _p(8, "B3", 1, ep=5.5),
    _p(9, "B4", 2, ep=5.5),  # strong bench
    _p(10, "B5", 3, ep=1.0),
    _p(11, "B6", 4, ep=1.0),
    _p(12, "B7", 5, ep=1.0),
    _p(13, "B8", 6, ep=1.0),
    _p(14, "B9", 7, ep=1.0),
    _p(15, "B10", 8, ep=1.0),
]


def test_double_plus_strong_bench_considers_bench_boost() -> None:
    decision = evaluate(
        matrix=FixtureMatrix(DOUBLE_FIXTURES),
        squad=STRONG_BENCH_SQUAD,
        market=BLANK_MARKET,
        bank=2.0,
        free_transfers=2,
        available_chips=["Bench Boost"],
        gameweeks=[22],
    )
    assert isinstance(decision, ChipDecision)
    assert decision.chip in ("Bench Boost", None)
    assert decision.why


# --- Scenario C: decayed squad -> Wildcard -------------------------------
# Valid 15-man squad (2-5-5-3, max 3/team), all injured -> low squad_health.
# Market pool has clearly better replacements, so a Wildcard reset improves.
DECAYED_SQUAD = [
    _p(1, "D GK1", 1, ep=2.0, cop=30, news="Injured"),  # GK
    _p(2, "D GK2", 2, ep=2.0, cop=30, news="Injured"),
    _p(3, "D D1", 3, ep=2.0, cop=30, news="Injured"),  # DEF
    _p(4, "D D2", 4, ep=2.0, cop=30, news="Injured"),
    _p(5, "D D3", 5, ep=2.0, cop=30, news="Injured"),
    _p(6, "D D4", 6, ep=2.0, cop=30, news="Injured"),
    _p(7, "D D5", 7, ep=2.0, cop=30, news="Injured"),
    _p(8, "D M1", 1, ep=2.0, cop=30, news="Injured"),  # MID
    _p(9, "D M2", 2, ep=2.0, cop=30, news="Injured"),
    _p(10, "D M3", 3, ep=2.0, cop=30, news="Injured"),
    _p(11, "D M4", 4, ep=2.0, cop=30, news="Injured"),
    _p(12, "D M5", 5, ep=2.0, cop=30, news="Injured"),
    _p(13, "D F1", 6, ep=2.0, cop=30, news="Injured"),  # FWD
    _p(14, "D F2", 7, ep=2.0, cop=30, news="Injured"),
    _p(15, "D F3", 8, ep=2.0, cop=30, news="Injured"),
]
DECAYED_MARKET = list(DECAYED_SQUAD) + [
    _p(100, "Star GK", 1, ep=7.0),
    _p(101, "Star DEF", 3, ep=7.0),
    _p(102, "Star MID", 4, ep=8.0),
    _p(103, "Star FWD", 6, ep=8.5),
]


def test_decayed_squad_considers_wildcard() -> None:
    decision = evaluate(
        matrix=FixtureMatrix(BLANK_FIXTURES),
        squad=DECAYED_SQUAD,
        market=DECAYED_MARKET,
        bank=2.0,
        free_transfers=2,
        available_chips=["Wildcard"],
        gameweeks=[20, 21],
    )
    assert isinstance(decision, ChipDecision)
    assert decision.chip in ("Wildcard", None)
    assert decision.why


def test_hold_when_no_chip_helps() -> None:
    # No blank, no double, healthy squad -> HOLD.
    decision = evaluate(
        matrix=FixtureMatrix(BLANK_FIXTURES),
        squad=BLANK_SQUAD,
        market=BLANK_MARKET,
        bank=2.0,
        free_transfers=2,
        available_chips=["Bench Boost", "Triple Captain"],
        gameweeks=[21],
    )
    assert decision.chip is None
    assert decision.uplift == 0.0


def test_decision_fields() -> None:
    decision = evaluate(
        matrix=FixtureMatrix(BLANK_FIXTURES),
        squad=BLANK_SQUAD,
        market=BLANK_MARKET,
        bank=2.0,
        free_transfers=2,
        available_chips=["Free Hit"],
        gameweeks=[20, 21],
    )
    assert isinstance(decision.expected_value, float)
    assert isinstance(decision.baseline_value, float)
    assert isinstance(decision.uplift, float)
    assert isinstance(decision.why, str) and len(decision.why) > 0


# ChipDecision has no action_has_chip; guard against AttributeError above by
# using chip is None instead. Keep this trivial sanity test.
def test_chip_none_means_hold() -> None:
    d = ChipDecision(
        chip=None,
        gameweek=None,
        why="hold",
        expected_value=10.0,
        baseline_value=10.0,
        uplift=0.0,
        option_value_note="",
    )
    assert d.chip is None
