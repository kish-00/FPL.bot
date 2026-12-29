"""Issue #8 regression: weeks present in the matrix but carrying no fixture
difficulties (blank weeks / beyond the feed) must be ignored by every chip
ranking, not crash ``min()`` or win a zero-score tie."""

from fplbot.agents.chip_agent import optimize_chip_timing

ALL_CHIPS = ("Wildcard", "Free Hit", "Bench Boost", "Triple Captain")


def test_empty_weeks_do_not_win_or_crash_any_chip() -> None:
    # GW1/GW3 are empty shells; GW2 has an easy fixture, GW4 only a tough one.
    result = optimize_chip_timing(
        {1: {}, 2: {10: 2, 11: 4}, 3: {}, 4: {10: 5}},
        gameweeks_remaining=4,
    )

    for chip in ALL_CHIPS:
        assert result[chip]["gameweek"] == 2
    # Triple Captain boost derives from the easiest fixture in the week.
    assert result["Triple Captain"]["expected_boost"] == 4


def test_tie_between_populated_weeks_goes_to_the_earlier_week() -> None:
    result = optimize_chip_timing(
        {2: {1: 3}, 1: {2: 3}},
        gameweeks_remaining=2,
    )

    for chip in ALL_CHIPS:
        assert result[chip]["gameweek"] == 1


def test_no_populated_weeks_means_no_chip_recommendations() -> None:
    result = optimize_chip_timing({1: {}, 3: {}}, gameweeks_remaining=3)

    assert set(result) == {"overall_recommendation"}
    assert result["overall_recommendation"]["priority_order"] == []
    assert result["overall_recommendation"]["total_expected_boost"] == 0


def test_single_chip_with_only_empty_weeks_is_omitted() -> None:
    result = optimize_chip_timing(
        {5: {}},
        available_chips=["Triple Captain"],
        gameweeks_remaining=5,
    )

    assert "Triple Captain" not in result
    assert result["overall_recommendation"]["chips_available"] == ["Triple Captain"]
