"""Tests for the agent orchestrator (Day 15).

Pure functions only — no network, no browser. Verifies gameweek parsing,
team lookup, and weekly plan assembly.
"""

from __future__ import annotations

import pytest

from fplbot.agent.chip_agent import ChipDecision
from fplbot.agent.orchestrator import (
    _current_and_next_gameweek,
    _teams_lookup,
    assemble_weekly_plan,
)
from fplbot.agent.transfer_plan import TransferDecision


def test_current_and_next_gameweek() -> None:
    events = [
        {"id": 16, "is_current": True, "deadline_time": "2026-12-19T11:00:00Z"},
        {"id": 17, "is_next": True, "deadline_time": "2026-12-26T11:00:00Z"},
        {"id": 18, "is_previous": False},
    ]
    cur, nxt = _current_and_next_gameweek(events)
    assert cur == 16
    assert nxt == 17


def test_teams_lookup() -> None:
    bootstrap = {
        "teams": [
            {"id": 1, "name": "Arsenal",
             "strength_defence_home": 4, "strength_defence_away": 3},
            {"id": 2, "name": "Aston Villa",
             "strength_defence_home": 3, "strength_defence_away": 5},
        ]
    }
    lookup = _teams_lookup(bootstrap)
    assert lookup[1]["name"] == "Arsenal"
    assert lookup[1]["strength_defence_home"] == 4
    assert lookup[2]["strength_defence_away"] == 5


def test_assemble_weekly_plan_transfers_only() -> None:
    td = TransferDecision(
        action="TRANSFER",
        transfers=[],
        plan=None,
        hit_cost=4,
        expected_gain_2gw=5.0,
        reason="1 transfer(s); -4pt hit; expected +5.0 EP over 2 GWs",
    )
    draft = assemble_weekly_plan(
        gameweek=17,
        transfer_decision=td,
        captain_pick=None,
        chip_decision=None,
    )
    assert draft.gameweek == 17
    assert draft.transfers == []
    assert "transfer" in draft.rationale_summary.lower()


def test_assemble_weekly_plan_with_chip_and_captain() -> None:
    chip = ChipDecision(
        chip="Free Hit", gameweek=20, why="blank gameweek",
        expected_value=55.0, baseline_value=50.0, uplift=5.0,
        option_value_note="",
    )
    class FakePick:
        player = type("P", (), {"web_name": "Haaland"})()
        score = 9.0
        rationale = "form x fixture x opposition"
    draft = assemble_weekly_plan(
        gameweek=20,
        transfer_decision=None,
        captain_pick=FakePick(),
        chip_decision=chip,
    )
    assert draft.chip is chip
    assert draft.chip.chip == "Free Hit"
    assert "blank gameweek" in draft.rationale_summary
    assert draft.captain is not None


def test_main_treats_empty_entry_id_as_omitted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import fplbot.agent.orchestrator as orch_mod

    seen: dict[str, object] = {}

    class FakeOrchestrator:
        def __init__(self, **kwargs: object) -> None:
            seen["entry_id"] = kwargs.get("entry_id")

        def run(self, gameweek: int | None = None, entry_id: int | None = None) -> object:
            seen["gameweek"] = gameweek
            return type(
                "Draft",
                (),
                {"gameweek": 17, "chip": None, "captain": None, "transfers": []},
            )()

    monkeypatch.setattr(orch_mod, "Orchestrator", FakeOrchestrator)

    assert orch_mod.main(["--entry-id", ""]) == 0
    assert seen == {"entry_id": None, "gameweek": None}
    assert "Gameweek 17" in capsys.readouterr().out

    assert orch_mod.main(["--entry-id", "12345", "--gameweek", "18"]) == 0
    assert seen == {"entry_id": 12345, "gameweek": 18}
