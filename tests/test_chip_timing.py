"""Regression cases for the chip planner used by the chips and full commands."""

from fplbot.agents.chip_agent import optimize_chip_timing


def test_skip_empty_gameweeks_for_all_chips() -> None:
    # Even a tough fixture should beat a blank week with the same zero ease count.
    result = optimize_chip_timing({1: {}, 2: {3: 5}, 3: {}})

    for chip in ("Wildcard", "Free Hit", "Bench Boost", "Triple Captain"):
        assert result[chip]["gameweek"] == 2
    assert result["Triple Captain"]["expected_boost"] == 1


def test_all_empty_gameweeks_have_no_chip_recommendations() -> None:
    result = optimize_chip_timing({1: {}, 2: {}})

    assert set(result) == {"overall_recommendation"}
    assert result["overall_recommendation"]["priority_order"] == []
    assert result["overall_recommendation"]["total_expected_boost"] == 0
