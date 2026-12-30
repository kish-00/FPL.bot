"""Offline tests for the fixture difficulty matrix (Day 5).

Uses a synthetic frozen fixture list: a normal single-fixture gameweek, a
double gameweek (team plays twice), and a blank gameweek (team plays zero).
No network access.
"""

from __future__ import annotations

from fplbot.agent.fixtures import FixtureMatrix, build_matrix
from fplbot.core.models import Fixture
from fplbot.data.fetcher import _fixtures_from_raw


def _fx(
    fid: int,
    gw: int,
    home: int,
    away: int,
    dh: int,
    da: int,
    finished: bool = False,
) -> Fixture:
    return Fixture(
        id=fid,
        gameweek=gw,
        team_h=home,
        team_a=away,
        difficulty_h=dh,
        difficulty_a=da,
        finished=finished,
        kickoff_time="2026-12-26T11:00:00Z",
    )


FIXTURES = [
    # GW 19: normal single fixtures
    _fx(1, 19, home=1, away=2, dh=3, da=3),
    _fx(2, 19, home=3, away=4, dh=2, da=4),
    # GW 20: team 1 has a DOUBLE (plays team 2 at home and team 5 away)
    _fx(3, 20, home=1, away=2, dh=2, da=4),
    _fx(4, 20, home=5, away=1, dh=3, da=5),
    _fx(5, 20, home=3, away=4, dh=3, da=3),
    # GW 21: team 1 has a BLANK (no fixture); everyone else plays once
    _fx(6, 21, home=2, away=3, dh=3, da=3),
    _fx(7, 21, home=4, away=5, dh=4, da=2),
]


def test_build_matrix_from_fixtures() -> None:
    matrix = build_matrix(FIXTURES)
    assert matrix.gameweeks() == [19, 20, 21]


def test_difficulty_single_and_double() -> None:
    matrix = FixtureMatrix(FIXTURES)
    # Single fixture: team 2 away at team 1 in GW19, difficulty_a = 3.
    assert matrix.difficulty(2, 19) == 3
    # Double: team 1 in GW20 has difficulties 2 (home) and 5 (away) -> avg 3.
    assert matrix.difficulty(1, 20) == 3
    # Unknown team/gameweek -> None.
    assert matrix.difficulty(99, 19) is None


def test_difficulty_window() -> None:
    matrix = FixtureMatrix(FIXTURES)
    # Team 1: GW19 diff 3 (home vs 2 dh=3), GW20 double avg 3, GW21 blank -> None.
    # Window of 3 from GW19: [3, 3] average = 3.0 (GW21 blank excluded).
    val = matrix.difficulty_window(1, 3)
    assert val is not None
    assert abs(val - 3.0) < 1e-9


def test_difficulty_window_anchored_at_start_gw() -> None:
    """difficulty_window(start_gw=GW20) must not cite GW19 fixtures (issue #24)."""
    matrix = FixtureMatrix(FIXTURES)
    # From GW20: GW20 diff 3, GW21 blank -> only GW20 counts -> avg 3.0.
    val = matrix.difficulty_window(1, 3, start_gw=20)
    assert val is not None
    assert abs(val - 3.0) < 1e-9


def test_difficulty_window_ignores_gw1_when_start_gw_is_later() -> None:
    """With start_gw=20, GW19 must not be included in the window."""
    matrix = FixtureMatrix(FIXTURES)
    # Window of 2 from GW20: [3] (GW21 blank excluded) -> avg 3.0.
    val = matrix.difficulty_window(1, 2, start_gw=20)
    assert val is not None
    assert abs(val - 3.0) < 1e-9


def test_doubles_detects_double_gameweek() -> None:
    matrix = FixtureMatrix(FIXTURES)
    d = matrix.doubles()
    assert 20 in d, "GW20 should be a double gameweek"
    assert 1 in d[20], "team 1 should be in GW20 doubles"
    # GW19 and GW21 have no doubles.
    assert 19 not in d
    assert 21 not in d


def test_blanks_detects_blank_gameweek() -> None:
    matrix = FixtureMatrix(FIXTURES)
    b = matrix.blanks(team_ids=[1, 2, 3, 4, 5])
    # GW21: team 1 blank.
    assert 21 in b
    assert 1 in b[21], "team 1 should be blank in GW21"
    # GW19: teams 1,2,3,4 play; team 5 does not -> blank.
    assert b.get(19) == [5], f"GW19 blanks: {b.get(19)}"
    # GW21: team 1 blank.
    assert 1 in b[21], "team 1 should be blank in GW21"
    # GW20: all five teams play (team 1 doubles) -> no blanks.
    assert 20 not in b


def test_has_double_and_has_blank() -> None:
    matrix = FixtureMatrix(FIXTURES)
    assert matrix.has_double(1, 20) is True
    assert matrix.has_double(1, 19) is False
    assert matrix.has_blank(1, 21) is True
    assert matrix.has_blank(1, 19) is False


def test_build_matrix_helper() -> None:
    matrix = build_matrix(FIXTURES)
    assert isinstance(matrix, FixtureMatrix)
    assert len(matrix.fixtures_for(1, 20)) == 2  # double


def test_fixture_accepts_none_gameweek() -> None:
    """Regression test for issue #26a: postponed fixtures (event: null)
    produce gameweek=None and must not raise int(None)."""
    fx = Fixture(
        id=1,
        gameweek=None,
        team_h=1,
        team_a=2,
        difficulty_h=3,
        difficulty_a=3,
    )
    assert fx.gameweek is None
    assert fx.id == 1


def test_fixtures_from_raw_accepts_null_event() -> None:
    """Regression test for issue #26a: _fixtures_from_raw must convert
    raw fixtures with event: null to gameweek=None without int(None)."""
    raw = [
        {
            "id": 42,
            "event": None,  # postponed fixture
            "team_h": 1,
            "team_a": 2,
            "team_h_score": None,
            "team_a_score": None,
            "finished": False,
            "kickoff_time": None,
            "difficulty_h": 3,
            "difficulty_a": 3,
        }
    ]
    fixtures = _fixtures_from_raw(raw)
    assert len(fixtures) == 1
    assert fixtures[0].id == 42
    assert fixtures[0].gameweek is None
