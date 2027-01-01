"""Tests for the multi-gameweek optimizer."""

from __future__ import annotations

from fplbot.core.models import Player
from fplbot.optimize.multi_gw import (
    ALL_CHIPS,
    CHIP_BENCH_BOOST,
    CHIP_TRIPLE_CAPTAIN,
    solve_multi_gameweek,
)


def _make_players(n_per_pos: int = 6) -> list[Player]:
    """Generate a synthetic player pool large enough for a valid 15-man squad."""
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
                    team_name=f"Team{i % 10}",
                    position=pos,  # type: ignore[arg-type]
                    price=4.5 + (i * 0.5),
                    now_cost=int((4.5 + i * 0.5) * 10),
                    element_type=etype,
                    team_id=i % 10,
                    ep_next=2.0 + (i * 0.3),
                    form=3.0,
                    selected_by_percent=10.0,
                )
            )
            pid += 1
    return players


def _make_valid_squad(players: list[Player]) -> list[Player]:
    """Create a valid 15-man squad from the player pool."""
    squad = []
    for _pos, etype, count in [("GK", 1, 2), ("DEF", 2, 5), ("MID", 3, 5), ("FWD", 4, 3)]:
        pos_players = [p for p in players if p.element_type == etype][:count]
        squad.extend(pos_players)
    return squad


def test_solve_multi_gameweek_returns_valid_plans() -> None:
    players = _make_players()
    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        players=players,
        available_chips=[],
        solver_time_limit=30,
        max_pool=50,
    )

    assert len(result.horizon) == 3
    assert result.total_expected_points > 0
    assert result.solve_time_seconds > 0

    for plan in result.horizon:
        assert len(plan.squad) == 15
        assert len(plan.starting_11) == 11
        assert len(plan.bench) == 4
        assert plan.captain is not None
        assert plan.vice_captain is not None
        assert plan.chip is None  # no chips available


def test_solve_multi_gameweek_respects_budget() -> None:
    players = _make_players()
    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        players=players,
        available_chips=[],
        solver_time_limit=30,
        max_pool=50,
    )

    for plan in result.horizon:
        assert plan.total_cost <= 100.0


def test_solve_multi_gameweek_chips_applied() -> None:
    players = _make_players()
    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        players=players,
        available_chips=[CHIP_BENCH_BOOST, CHIP_TRIPLE_CAPTAIN],
        solver_time_limit=30,
        max_pool=50,
    )

    # At least one chip should be used if it adds value
    chips_used = {p.chip for p in result.horizon if p.chip is not None}
    assert chips_used.issubset({CHIP_BENCH_BOOST, CHIP_TRIPLE_CAPTAIN})


def test_solve_multi_gameweek_position_counts() -> None:
    players = _make_players()
    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        players=players,
        available_chips=[],
        solver_time_limit=30,
        max_pool=50,
    )

    from collections import Counter

    for plan in result.horizon:
        squad_counts = Counter(p.position for p in plan.squad)  # type: ignore[arg-type]
        assert squad_counts["GK"] == 2
        assert squad_counts["DEF"] == 5
        assert squad_counts["MID"] == 5
        assert squad_counts["FWD"] == 3


def test_solve_multi_gameweek_all_chips() -> None:
    """Test that all chip types are accepted without error."""
    players = _make_players()
    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        players=players,
        available_chips=ALL_CHIPS,
        solver_time_limit=30,
        max_pool=50,
    )

    # Chips used should be a subset of available chips
    for chip in result.chips_used:
        assert chip in ALL_CHIPS


def test_solve_multi_gameweek_with_current_squad() -> None:
    """Test with a valid current squad."""
    players = _make_players()
    current_squad = _make_valid_squad(players)

    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        current_squad=current_squad,
        players=players,
        available_chips=[],
        solver_time_limit=30,
        max_pool=50,
    )

    assert len(result.horizon) == 3
    assert result.total_expected_points > 0


def test_solve_multi_gameweek_infeasible_current_squad_fallback() -> None:
    """Test that an invalid current squad fails loudly instead of silently
    solving a different problem without the user's squad (issue #21)."""
    import pytest

    players = _make_players()
    # Create an invalid squad (3 GKs, 0 FWDs) - should make problem infeasible
    invalid_squad = [p for p in players if p.position == "GK"][:3]
    invalid_squad.extend([p for p in players if p.position == "DEF"][:12])

    with pytest.raises(RuntimeError):
        solve_multi_gameweek(
            horizon=3,
            budget=100.0,
            current_squad=invalid_squad,
            players=players,
            available_chips=[],
            solver_time_limit=30,
            max_pool=50,
        )


def test_solve_multi_gameweek_allows_transfers_at_gw1_with_current_squad() -> None:
    """Regression test for issue #21: with a current squad, GW1 transfer vars
    must NOT be forced to zero — the solver should be free to transfer at GW1
    when it is clearly beneficial."""
    players = _make_players()
    current_squad = _make_valid_squad(players)

    # Make one current-squad MID terrible, and an available MID outstanding at
    # the same price, so a GW1 transfer gains far more than the 4pt hit cost.
    current_mid = next(p for p in current_squad if p.position == "MID")
    current_mid.ep_next = 0.1

    squad_ids = {p.id for p in current_squad}
    available_mids = [p for p in players if p.id not in squad_ids and p.position == "MID"]
    great_mid = available_mids[0]
    great_mid.ep_next = 10.0
    great_mid.price = current_mid.price
    great_mid.now_cost = int(great_mid.price * 10)

    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        current_squad=current_squad,
        players=players,
        available_chips=[],
        solver_time_limit=60,
        max_pool=50,
    )

    assert len(result.horizon) == 3
    gw1 = result.horizon[0]
    gw1_ids = {p.id for p in gw1.squad}
    # Either the terrible MID was dropped or the great MID was brought in:
    # GW1 transfers were not frozen to zero.
    assert current_mid.id not in gw1_ids or great_mid.id in gw1_ids


def test_multi_gw_excludes_unavailable_players_from_buy_pool() -> None:
    """Regression test for issue #26b: unavailable players (status != 'a')
    must never be selected into the squad or starting XI by the MILP."""
    players = _make_players()
    # Mark one MID as unavailable (not available / injured). Pick one NOT in the
    # current squad (squad takes the first 5 MIDs; the 6th is in the buy pool).
    all_mids = [p for p in players if p.position == "MID"]
    unavailable_mid = all_mids[5]
    unavailable_mid.status = "n"  # not available

    current_squad = _make_valid_squad(players)
    # Ensure the unavailable MID is NOT in the current squad (it's in the buy pool).
    squad_ids = {p.id for p in current_squad}
    assert unavailable_mid.id not in squad_ids

    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        current_squad=current_squad,
        players=players,
        available_chips=[],
        solver_time_limit=60,
        max_pool=50,
    )

    for plan in result.horizon:
        squad_ids = {p.id for p in plan.squad}
        starting_ids = {p.id for p in plan.starting_11}
        assert unavailable_mid.id not in squad_ids
        assert unavailable_mid.id not in starting_ids


def test_multi_gw_excludes_zero_chance_players_from_buy_pool() -> None:
    """Regression test for issue #26b: players with zero chance of playing
    must never be selected into the squad or starting XI by the MILP."""
    players = _make_players()
    zero_chance_mid = [p for p in players if p.position == "MID"][5]
    zero_chance_mid.chance_of_playing_next_round = 0

    current_squad = _make_valid_squad(players)
    squad_ids = {p.id for p in current_squad}
    assert zero_chance_mid.id not in squad_ids

    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        current_squad=current_squad,
        players=players,
        available_chips=[],
        solver_time_limit=60,
        max_pool=50,
    )

    for plan in result.horizon:
        squad_ids = {p.id for p in plan.squad}
        starting_ids = {p.id for p in plan.starting_11}
        assert zero_chance_mid.id not in squad_ids
        assert zero_chance_mid.id not in starting_ids


def test_multi_gw_keeps_unavailable_current_squad_players() -> None:
    """Regression test for issue #26b: unavailable players already owned in the
    current squad must be retained (the solver can transfer them out, but must
    not be forced to drop them via pool exclusion)."""
    players = _make_players()
    current_squad = _make_valid_squad(players)
    # Make an owned GK unavailable — the solver must still be allowed to keep
    # or transfer them, not exclude them from the pool entirely.
    owned_gk = next(p for p in current_squad if p.position == "GK")
    owned_gk.status = "n"

    result = solve_multi_gameweek(
        horizon=3,
        budget=100.0,
        current_squad=current_squad,
        players=players,
        available_chips=[],
        solver_time_limit=60,
        max_pool=50,
    )

    assert len(result.horizon) == 3
    for plan in result.horizon:
        assert len(plan.squad) == 15
        assert len(plan.starting_11) == 11


def test_multi_gw_free_transfer_cap_never_exceeds_two() -> None:
    """FTs available per GW must never exceed 2 (1 free + max 1 carryover).

    Regression test: the ft_rem binary encoding previously allowed
    ft_rem_1=1 AND ft_rem_2=1 simultaneously (weighted value 3) because the
    cap was ``ft_rem_1 + ft_rem_2 <= 2`` instead of the weighted
    ``ft_rem_1 + 2*ft_rem_2 <= 2``. That let the solver carry a phantom value
    of 3 FTs into the next GW and make 3+ free transfers per GW.

    With horizon=1, GW1 starts with exactly 1 free transfer. Forcing 3
    transfers at GW1 means 1 free + 2 hits = 8 hit points charged.
    If the FT cap is broken, the solver may charge fewer hits than it should.
    """
    players = _make_players(n_per_pos=10)
    current_squad = _make_valid_squad(players)

    # Make 3 current-squad MIDs terrible so the solver wants them all out at GW1.
    squad_mids = [p for p in current_squad if p.position == "MID"][:3]
    for p in squad_mids:
        p.ep_next = 0.1

    # 3 great replacement MIDs at the same prices.
    squad_ids = {p.id for p in current_squad}
    available_mids = [p for p in players if p.id not in squad_ids and p.position == "MID"][:3]
    for p, replacement in zip(squad_mids, available_mids, strict=True):
        replacement.ep_next = 10.0
        replacement.price = p.price
        replacement.now_cost = int(replacement.price * 10)

    result = solve_multi_gameweek(
        horizon=1,
        budget=100.0,
        current_squad=current_squad,
        players=players,
        available_chips=[],
        solver_time_limit=60,
        max_pool=50,
    )

    gw1 = result.horizon[0]
    # With horizon=1, transfers_in is computed from prev_squad_ids (empty at GW1),
    # so we assert on hit_count instead: GW1 starts with 1 free transfer,
    # 3 transfers means 2 hits = 8 points.
    assert gw1.hit_count == 2, (
        f"Expected exactly 2 hits (1 free FT + 2 hits at GW1) but got "
        f"{gw1.hit_count} hits. FT cap may be allowing extra free transfers."
    )
    assert result.total_transfer_cost_points == 8, (
        f"Expected exactly 8 hit points (2 hits x 4) but got "
        f"{result.total_transfer_cost_points}. Hit cost may be miscomputed."
    )


def test_starting_ft_must_be_zero_one_or_two() -> None:
    """``starting_ft`` is validated: 3+ free transfers is not a legal FPL state."""
    import pytest

    with pytest.raises(ValueError, match="starting_ft must be 0, 1, or 2"):
        solve_multi_gameweek(
            horizon=1,
            budget=100.0,
            players=_make_players(),
            starting_ft=3,  # type: ignore[arg-type]
        )


def test_banked_two_free_transfers_roll_as_two_never_three() -> None:
    """With two banked free transfers the solver never sees three in a GW.

    Regression test for the carryover: ``ft_available`` is 2 at GW1
    (``starting_ft=2``) and ``min(2, remaining + 1)`` afterwards, and the
    hits charged in each GW must be exactly ``max(0, transfers - available)``.
    """
    players = _make_players(n_per_pos=10)
    current_squad = _make_valid_squad(players)

    # Make every current player terrible and every replacement excellent, so
    # the solver uses every free transfer it is allowed and takes hits when
    # it keeps going — exactly the situation where a phantom third free
    # transfer would show up as an under-charged hit count.
    squad_ids = {p.id for p in current_squad}
    for p in current_squad:
        p.ep_next = 0.1
    for p in players:
        if p.id not in squad_ids:
            p.ep_next = 9.0

    result = solve_multi_gameweek(
        horizon=3,
        budget=150.0,
        current_squad=current_squad,
        players=players,
        available_chips=[],
        starting_ft=2,
        solver_time_limit=60,
        max_pool=50,
    )

    # Reconstruct the free-transfer chain from the plan alone: GW1 starts with
    # the two banked transfers, then min(2, unused + 1) each gameweek. Every hit
    # charged must equal transfers made beyond that availability — a phantom
    # third free transfer would show up as fewer hits than this arithmetic.
    available = 2
    for i, plan in enumerate(result.horizon):
        made = len(plan.transfers_in)
        assert available <= 2
        assert plan.hit_count == max(0, made - available), (
            f"GW{i + 1}: charged {plan.hit_count} hits for {made} transfers "
            f"with {available} free — free-transfer accounting is off"
        )
        available = min(2, max(0, available - made) + 1)

    # The solver used the banked transfers: GW1 reports its moves against the
    # user's actual squad (not an empty one) and pays hits only beyond them.
    assert len(result.horizon[0].transfers_in) == len(result.horizon[0].transfers_out)
    assert result.horizon[0].hit_count == max(0, len(result.horizon[0].transfers_in) - 2)
