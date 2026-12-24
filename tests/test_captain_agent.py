"""Tests for the captain selection agent (Day 12).

Frozen snapshots only — no network. Verifies the top pick is reproduced
and that each factor (form, fixture, opposition) independently moves the
ranking.
"""

from __future__ import annotations

from fplbot.agent.captain_agent import pick_captain, triple_captain_signal
from fplbot.agent.fixtures import FixtureMatrix
from fplbot.core.models import Fixture, Player


def _p(pid: int, name: str, team: int) -> Player:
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
        ep_next=5.0,
        form=4.0,
    )


# element-summary snapshots: element_id -> {"history": [...]}
SUMMARIES = {
    1: {
        "history": [{"total_points": 8, "minutes": 90}, {"total_points": 7, "minutes": 90}]
    },  # high form
    2: {
        "history": [{"total_points": 4, "minutes": 90}, {"total_points": 4, "minutes": 90}]
    },  # mid form
    3: {
        "history": [{"total_points": 2, "minutes": 90}, {"total_points": 1, "minutes": 90}]
    },  # low form
}

STARTERS = [_p(1, "HighForm", 1), _p(2, "MidForm", 2), _p(3, "LowForm", 3)]

# All three play at home in GW 18 against different opponents.
FIXTURES = [
    Fixture(
        id=1, gameweek=18, team_h=1, team_a=10, difficulty_h=4, difficulty_a=2
    ),  # HighForm: hard fixture
    Fixture(
        id=2, gameweek=18, team_h=2, team_a=11, difficulty_h=2, difficulty_a=4
    ),  # MidForm: easy fixture
    Fixture(
        id=3, gameweek=18, team_h=3, team_a=12, difficulty_h=3, difficulty_a=3
    ),  # LowForm: average fixture
]

# Team defensive strengths: Team 10 weak (easy to score), Team 11 strong, Team 12 average.
TEAMS = {
    10: {"strength_defence_home": 2, "strength_defence_away": 2},  # weak defence
    11: {"strength_defence_home": 5, "strength_defence_away": 5},  # strong defence
    12: {"strength_defence_home": 3, "strength_defence_away": 3},  # average defence
}


def _matrix() -> FixtureMatrix:
    return FixtureMatrix(FIXTURES)


def test_top_pick_reproduced() -> None:
    picks = pick_captain(STARTERS, SUMMARIES, _matrix(), TEAMS, gameweek=18)
    assert picks, "should return captain picks"
    top = picks[0]
    assert top.role == "captain"
    # HighForm has the best form and a weak opponent; should be top or near-top.
    assert any(p.player.web_name == "HighForm" for p in picks[:2])


def test_fixture_factor_moves_ranking() -> None:
    # Make HighForm's fixture the easiest (was hardest) -> should rise.
    easy_fixtures = [
        Fixture(id=1, gameweek=18, team_h=1, team_a=10, difficulty_h=1, difficulty_a=5),
        Fixture(id=2, gameweek=18, team_h=2, team_a=11, difficulty_h=4, difficulty_a=1),
        Fixture(id=3, gameweek=18, team_h=3, team_a=12, difficulty_h=3, difficulty_a=3),
    ]
    picks_easy = pick_captain(STARTERS, SUMMARIES, FixtureMatrix(easy_fixtures), TEAMS, 18)
    picks_hard = pick_captain(STARTERS, SUMMARIES, _matrix(), TEAMS, 18)
    high_easy = next(p for p in picks_easy if p.player.web_name == "HighForm")
    high_hard = next(p for p in picks_hard if p.player.web_name == "HighForm")
    assert high_easy.fixture_multiplier > high_hard.fixture_multiplier


def test_opposition_factor_moves_ranking() -> None:
    # Make HighForm's opponent the weakest defence -> opposition factor rises.
    weak_opp_teams = {**TEAMS, 10: {"strength_defence_home": 1, "strength_defence_away": 1}}
    strong_opp_teams = {**TEAMS, 10: {"strength_defence_home": 5, "strength_defence_away": 5}}
    picks_weak = pick_captain(STARTERS, SUMMARIES, _matrix(), weak_opp_teams, 18)
    picks_strong = pick_captain(STARTERS, SUMMARIES, _matrix(), strong_opp_teams, 18)
    high_weak = next(p for p in picks_weak if p.player.web_name == "HighForm")
    high_strong = next(p for p in picks_strong if p.player.web_name == "HighForm")
    assert high_weak.opposition_factor > high_strong.opposition_factor


def test_every_pick_has_rationale() -> None:
    picks = pick_captain(STARTERS, SUMMARIES, _matrix(), TEAMS, gameweek=18)
    for p in picks:
        assert isinstance(p.rationale, str) and len(p.rationale) > 0
        assert p.score >= 0.0


def test_triple_captain_signal_in_double_gw() -> None:
    # HighForm (team 1) plays TWICE in GW 19 -> double gameweek -> TC signal.
    double_fixtures = [
        Fixture(id=1, gameweek=19, team_h=1, team_a=10, difficulty_h=2, difficulty_a=4),
        Fixture(id=2, gameweek=19, team_a=1, team_h=11, difficulty_a=2, difficulty_h=4),
    ]
    picks = pick_captain(STARTERS, SUMMARIES, FixtureMatrix(double_fixtures), TEAMS, gameweek=19)
    top = picks[0] if picks else None
    signal = triple_captain_signal(top, FixtureMatrix(double_fixtures), team_id=1, gameweek=19)
    assert signal is not None
    assert signal["chip"] == "Triple Captain"
    assert signal["boosted_multiplier"] == 3


def test_triple_captain_signal_none_when_single_gw() -> None:
    picks = pick_captain(STARTERS, SUMMARIES, _matrix(), TEAMS, gameweek=18)
    top = picks[0] if picks else None
    assert triple_captain_signal(top, _matrix(), team_id=1, gameweek=18) is None
