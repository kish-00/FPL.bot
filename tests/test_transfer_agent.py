"""Tests for the transfer candidate engine (Day 10).

Frozen snapshots only — no network. Verifies expected ordering, injury
demotion, and the budget affordability filter.
"""

from __future__ import annotations

from fplbot.agent.fixtures import FixtureMatrix
from fplbot.agent.transfer_agent import buy_candidates, sell_candidates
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


# element-summary snapshots: element_id -> {"history": [...]}
SUMMARIES = {
    # in-form midfielder
    1: {"history": [{"total_points": 6, "minutes": 90}, {"total_points": 8, "minutes": 90}]},
    # poor form midfielder
    2: {"history": [{"total_points": 1, "minutes": 90}, {"total_points": 0, "minutes": 90}]},
    # mid-form forward
    3: {"history": [{"total_points": 4, "minutes": 90}, {"total_points": 5, "minutes": 90}]},
    # strong forward
    4: {"history": [{"total_points": 7, "minutes": 90}, {"total_points": 6, "minutes": 90}]},
    # no history
    5: {"history": []},
}

SQUAD = [
    _p(1, "InForm", "MID", 8.0, 1, form=6.0, minutes=450),
    _p(2, "PoorForm", "MID", 7.0, 1, form=1.0, minutes=450),
    _p(3, "MidPriced", "FWD", 9.0, 2, form=3.0, minutes=450),
]

MARKET = [
    _p(4, "StrongBuy", "MID", 7.0, 1, form=7.0, minutes=450),
    _p(5, "NoHistory", "MID", 6.0, 3, form=2.0, minutes=0),
    _p(6, "Injured", "FWD", 10.0, 2, form=6.0, minutes=450, cop=30, news="Injured - ankle"),
    _p(7, "Cheap", "FWD", 4.0, 4, form=1.0, minutes=450),
    _p(8, "PricedOut", "FWD", 20.0, 4, form=8.0, minutes=450),
]

FIXTURES = [
    Fixture(id=1, gameweek=18, team_h=1, team_a=2, difficulty_h=2, difficulty_a=4),
    Fixture(id=2, gameweek=19, team_h=1, team_a=3, difficulty_h=3, difficulty_a=3),
    Fixture(id=3, gameweek=20, team_h=4, team_a=1, difficulty_h=3, difficulty_a=2),
]


def _matrix() -> FixtureMatrix:
    return FixtureMatrix(FIXTURES)


def test_sell_orders_poor_form_first() -> None:
    sells = sell_candidates(SQUAD, SUMMARIES, _matrix())
    # PoorForm (form 1.0) should outrank InForm (form 6.0) as a sell candidate.
    assert sells[0].player.web_name == "PoorForm", [c.player.web_name for c in sells]
    assert all(c.rationale for c in sells), "every sell candidate needs a rationale"


def test_injured_player_demoted_in_buys() -> None:
    buys = buy_candidates(MARKET, SQUAD, SUMMARIES, _matrix(), bank=10.0)
    names = [c.player.web_name for c in buys]
    # Injured player should not be top-ranked despite high form.
    assert names[0] != "Injured", names
    # StrongBuy should rank above Injured.
    assert names.index("StrongBuy") < names.index("Injured"), names


def test_budget_filter_excludes_unaffordable() -> None:
    buys = buy_candidates(MARKET, SQUAD, SUMMARIES, _matrix(), bank=2.0)
    names = [c.player.web_name for c in buys]
    # PricedOut at £20m exceeds bank + max squad sell (£9m) = £11m.
    assert "PricedOut" not in names, names
    # Everything returned must be affordable.
    max_affordable = 2.0 + max(p.price for p in SQUAD)
    for c in buys:
        assert c.price <= max_affordable + 0.01, f"{c.player.web_name} £{c.price}"


def test_every_candidate_has_rationale() -> None:
    for c in sell_candidates(SQUAD, SUMMARIES, _matrix()) + buy_candidates(
        MARKET, SQUAD, SUMMARIES, _matrix(), bank=10.0
    ):
        assert isinstance(c.rationale, str) and len(c.rationale) > 0
        assert c.score >= 0.0
