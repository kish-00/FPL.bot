"""Tests for FPL.bot core models and data fetching."""

from __future__ import annotations

from fplbot.core.models import Player, Squad


def test_player_creation() -> None:
    p = Player(
        id=1,
        web_name="Saka",
        first_name="Bukayo",
        last_name="Saka",
        team_name="Arsenal",
        position="MID",
        price=8.0,
        now_cost=80,
        element_type=3,
        team_id=1,
        ep_next=4.22,
        form=6.5,
        selected_by_percent=45.0,
    )
    assert p.id == 1
    assert p.price == 8.0
    assert p.is_available is True


def test_player_value_metrics() -> None:
    p = Player(
        id=2,
        web_name="Test",
        first_name="T",
        last_name="Test",
        team_name="Arsenal",
        position="FWD",
        price=10.0,
        now_cost=100,
        element_type=4,
        team_id=1,
        ep_next=6.0,
        form=9.0,
    )
    assert p.value_form == 0.9  # 9.0 / 10.0
    assert p.value_ep == 0.6  # 6.0 / 10.0


def test_squad_validation() -> None:
    # 2 GK, 5 DEF, 5 MID, 3 FWD = 15 players
    players = []
    for i in range(2):
        players.append(
            Player(
                id=i,
                web_name=f"GK{i}",
                first_name="GK",
                last_name=str(i),
                team_name="Arsenal",
                position="GK",
                price=4.5,
                now_cost=45,
                element_type=1,
                team_id=1,
            )
        )
    for i in range(2, 7):
        players.append(
            Player(
                id=i,
                web_name=f"DEF{i}",
                first_name="DEF",
                last_name=str(i),
                team_name="Arsenal",
                position="DEF",
                price=4.5,
                now_cost=45,
                element_type=2,
                team_id=1,
            )
        )
    for i in range(7, 12):
        players.append(
            Player(
                id=i,
                web_name=f"MID{i}",
                first_name="MID",
                last_name=str(i),
                team_name="Arsenal",
                position="MID",
                price=5.0,
                now_cost=50,
                element_type=3,
                team_id=1,
            )
        )
    for i in range(12, 15):
        players.append(
            Player(
                id=i,
                web_name=f"FWD{i}",
                first_name="FWD",
                last_name=str(i),
                team_name="Arsenal",
                position="FWD",
                price=6.0,
                now_cost=60,
                element_type=4,
                team_id=1,
            )
        )

    squad = Squad(players=players)
    assert squad.is_valid is True
    assert len(squad.players) == 15
    assert squad.total_cost == sum(p.price for p in players)


def test_squad_invalid_wrong_count() -> None:
    players = [
        Player(
            id=1,
            web_name="X",
            first_name="X",
            last_name="X",
            team_name="Arsenal",
            position="GK",
            price=4.5,
            now_cost=45,
            element_type=1,
            team_id=1,
        )
    ]
    squad = Squad(players=players)
    assert squad.is_valid is False


def test_team_limit_property() -> None:
    players = [
        Player(
            id=1,
            web_name="P1",
            first_name="P",
            last_name="1",
            team_name="Arsenal",
            position="GK",
            price=4.5,
            now_cost=45,
            element_type=1,
            team_id=1,
        ),
        Player(
            id=2,
            web_name="P2",
            first_name="P",
            last_name="2",
            team_name="Arsenal",
            position="DEF",
            price=4.5,
            now_cost=45,
            element_type=2,
            team_id=1,
        ),
        Player(
            id=3,
            web_name="P3",
            first_name="P",
            last_name="3",
            team_name="Chelsea",
            position="DEF",
            price=4.5,
            now_cost=45,
            element_type=2,
            team_id=2,
        ),
    ]
    squad = Squad(players=players)
    assert squad.team_count(1) == 2
    assert squad.team_count(2) == 1
    assert squad.team_count(99) == 0
