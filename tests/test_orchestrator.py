"""Tests for the agent orchestrator (Day 15).

Pure functions only — no network, no browser. Verifies gameweek parsing,
team lookup, weekly plan assembly, and idempotent skip behavior.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from fplbot.agent import orchestrator as orch_mod
from fplbot.agent.chip_agent import ChipDecision
from fplbot.agent.fixtures import FixtureMatrix
from fplbot.agent.orchestrator import (
    Orchestrator,
    _current_and_next_gameweek,
    _parse_event_deadline,
    _teams_lookup,
    assemble_weekly_plan,
)
from fplbot.agent.transfer_plan import TransferDecision


def _future_iso(days: int = 7) -> str:
    """A deadline safely in the future relative to now (no hardcoded dates)."""
    moment = datetime.now(timezone.utc) + timedelta(days=days)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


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
            {"id": 1, "name": "Arsenal", "strength_defence_home": 4, "strength_defence_away": 3},
            {
                "id": 2,
                "name": "Aston Villa",
                "strength_defence_home": 3,
                "strength_defence_away": 5,
            },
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
        chip="Free Hit",
        gameweek=20,
        why="blank gameweek",
        expected_value=55.0,
        baseline_value=50.0,
        uplift=5.0,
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
            self.guardrails = type("G", (), {"write_enabled": False})()

        def run(self, gameweek: int | None = None, entry_id: int | None = None) -> object:
            seen["gameweek"] = gameweek
            return type(
                "Draft",
                (),
                {
                    "gameweek": 17,
                    "kind": "plan",
                    "chip": None,
                    "captain": None,
                    "transfers": [],
                },
            )()

    monkeypatch.setattr(orch_mod, "Orchestrator", FakeOrchestrator)

    assert orch_mod.main(["--entry-id", ""]) == 0
    assert seen == {"entry_id": None, "gameweek": None}
    assert "Gameweek 17" in capsys.readouterr().out

    assert orch_mod.main(["--entry-id", "12345", "--gameweek", "18"]) == 0
    assert seen == {"entry_id": 12345, "gameweek": 18}


def test_skip_draft_is_idempotent(tmp_path: Path, monkeypatch) -> None:
    """_last_draft() returns a no-op draft marked as an idempotent skip."""
    from fplbot.agent import orchestrator as orch_mod

    # Point LAST_RUN at a temp file so repo state is not touched.
    last_run = tmp_path / "last_run.json"
    last_run.write_text(
        json.dumps(
            {
                "last_run": "2026-12-24T13:16:13Z",
                "gameweek": 17,
                "decisions": {"gameweek": 17},
            }
        )
    )
    monkeypatch.setattr(orch_mod, "LAST_RUN", last_run)

    orch = Orchestrator(entry_id=None)
    draft = orch._last_draft()
    assert draft.kind == "skip"
    assert draft.rationale_summary == "hold: idempotent skip (gameweek already processed)"
    assert draft.chip.chip is None
    assert draft.captain is None
    assert draft.transfers == []
    assert draft.gameweek == 17


def test_run_skips_already_processed_gameweek(tmp_path: Path, monkeypatch) -> None:
    """Skips already-processed GW and journals it (no last_run overwrite)."""
    from fplbot.agent import orchestrator as orch_mod

    last_run = tmp_path / "last_run.json"
    journal = tmp_path / "journal.md"
    monkeypatch.setattr(orch_mod, "LAST_RUN", last_run)
    monkeypatch.setattr(orch_mod, "JOURNAL", journal)

    # Simulate last_run.json already having GW17 processed.
    last_run.write_text(
        json.dumps(
            {
                "last_run": "2026-12-24T13:16:13Z",
                "gameweek": 17,
                "decisions": {"gameweek": 17},
            }
        )
    )

    orch = Orchestrator(entry_id=None)
    draft = orch.run(gameweek=17)
    assert draft.kind == "skip"
    assert draft.rationale_summary == "hold: idempotent skip (gameweek already processed)"
    assert draft.chip.chip is None

    # last_run must NOT be overwritten by the skip (publisher invariant).
    assert json.loads(last_run.read_text())["gameweek"] == 17

    # Journal should contain the skip entry.
    journal_text = journal.read_text()
    assert "Gameweek 17" in journal_text
    assert "idempotent skip" not in journal_text.lower()  # journal records facts, not skip label


def test_dry_run_does_not_mark_gameweek_processed(tmp_path: Path, monkeypatch) -> None:
    """A dry-run must not mark a gameweek as processed (so --confirm still publishes).

    No network, no browser, no repo state: observe/orient/decide are faked and
    PLAN_JSON/PLAN_MD/LAST_RUN/JOURNAL all point at tmp_path.
    """
    from fplbot.agent import orchestrator as orch_mod
    from fplbot.agent.fixtures import FixtureMatrix
    from fplbot.agent.guardrails import Guardrails
    from fplbot.agent.transfer_plan import TransferDecision

    last_run = tmp_path / "last_run.json"
    journal = tmp_path / "journal.md"
    plan_json = tmp_path / "plan.json"
    plan_md = tmp_path / "plan.md"
    monkeypatch.setattr(orch_mod, "LAST_RUN", last_run)
    monkeypatch.setattr(orch_mod, "JOURNAL", journal)
    monkeypatch.setattr(orch_mod, "PLAN_JSON", plan_json)
    monkeypatch.setattr(orch_mod, "PLAN_MD", plan_md)
    # GW16 processed; GW17 not yet.
    last_run.write_text(
        json.dumps(
            {
                "last_run": "2026-12-24T13:16:13Z",
                "gameweek": 16,
                "decisions": {"gameweek": 16},
            }
        )
    )

    def fake_observe():
        bootstrap = {
            "events": [
                {"id": 16, "is_current": True, "deadline_time": "2026-12-19T11:00:00Z"},
                {"id": 17, "is_next": True, "deadline_time": "2026-12-26T11:00:00Z"},
            ],
            "teams": [],
        }
        return bootstrap, [], FixtureMatrix([])

    def fake_orient(bootstrap, current_gw):
        return {
            "gameweek": current_gw,
            "deadline": "2026-12-26T11:00:00Z",
            "session_available": False,
            "squad": [],
            "bank": 100.0,
            "free_transfers": 2,
            "chips_remaining": [],
            "chips_used": [],
            "placeholder": True,
        }

    def fake_decide(matrix, bootstrap, state):
        td = TransferDecision(
            action="HOLD",
            transfers=[],
            plan=None,
            hit_cost=0,
            expected_gain_2gw=0.0,
            reason="hold: no change justified",
        )
        return None, td, []

    # Dry-run: computes a substantive plan but must not mark GW17 processed,
    # and must not write plan.json / plan.md.
    orch = Orchestrator(entry_id=None, guardrails=Guardrails(dry_run=True, confirm=False))
    monkeypatch.setattr(orch, "observe", fake_observe)
    monkeypatch.setattr(orch, "orient", fake_orient)
    monkeypatch.setattr(orch, "decide", fake_decide)
    draft = orch.run(gameweek=17)
    assert draft.kind == "plan"  # not a skip
    assert json.loads(last_run.read_text())["gameweek"] == 16  # unchanged
    assert not plan_json.exists()  # dry-run wrote no artifacts
    assert not plan_md.exists()

    # Confirm-run: GW17 now gets processed (not skipped).
    orch2 = Orchestrator(entry_id=None, guardrails=Guardrails(dry_run=False, confirm=True))
    monkeypatch.setattr(orch2, "observe", fake_observe)
    monkeypatch.setattr(orch2, "orient", fake_orient)
    monkeypatch.setattr(orch2, "decide", fake_decide)
    draft2 = orch2.run(gameweek=17)
    assert draft2.kind == "plan"
    assert json.loads(last_run.read_text())["gameweek"] == 17
    assert plan_json.exists() and plan_md.exists()

    # Re-run: idempotent skip, last_run untouched.
    draft3 = orch2.run(gameweek=17)
    assert draft3.kind == "skip"
    assert json.loads(last_run.read_text())["gameweek"] == 17


def test_extract_my_team_state_bank_from_top_level() -> None:
    """Bank read from top-level data['bank'] (tenths of £m, /10 -> £m)."""
    from fplbot.agent.orchestrator import _extract_my_team_state

    data = {
        "bank": 567890,  # 567890 tenths -> £56,789.0m (code divides by 10)
        "entry_history": [
            {"event": 18, "bank": 400000, "event_transfers": 0},
        ],
        "chips": [],
    }
    bank, ft, chips = _extract_my_team_state(data, 18)
    assert bank == 56789.0
    assert ft == 1  # 0 transfers made -> 1 free
    assert chips == []


def test_extract_my_team_state_bank_from_entry_history() -> None:
    """Bank falls back to current GW entry_history entry."""
    from fplbot.agent.orchestrator import _extract_my_team_state

    data = {
        "entry_history": [
            {"event": 17, "bank": 300000, "event_transfers": 1},
            {"event": 18, "bank": 450000, "event_transfers": 0},
        ],
        "chips": [],
    }
    bank, ft, chips = _extract_my_team_state(data, 18)
    assert bank == 45000.0
    assert ft == 1  # 0 transfers made -> 1 free


def test_extract_my_team_state_free_transfers_derived() -> None:
    """Free transfers derived from event_transfers (1 per GW, max 2)."""
    from fplbot.agent.orchestrator import _extract_my_team_state

    # 1 transfer already used -> 0 free remaining
    data = {
        "bank": 200000,
        "entry_history": [{"event": 18, "bank": 200000, "event_transfers": 1}],
        "chips": [],
    }
    bank, ft, chips = _extract_my_team_state(data, 18)
    assert bank == 20000.0
    assert ft == 0

    # No entry_history, no transfers info -> default 1
    data2 = {"bank": 200000, "chips": []}
    _, ft2, _ = _extract_my_team_state(data2, 18)
    assert ft2 == 1


def test_extract_my_team_state_entry_history_is_dict() -> None:
    """entry_history passed as a single dict (not a list) is handled."""
    from fplbot.agent.orchestrator import _extract_my_team_state

    data = {
        "bank": 100000,
        "entry_history": {"event": 18, "bank": 100000, "event_transfers": 0},
        "chips": [],
    }
    bank, ft, chips = _extract_my_team_state(data, 18)
    assert bank == 10000.0
    assert ft == 1


def test_extract_my_team_state_chips_returned_raw() -> None:
    """Chips returned raw (mapping to title-case happens in orient())."""
    from fplbot.agent.orchestrator import _extract_my_team_state

    data = {
        "bank": 100000,
        "entry_history": [{"event": 18, "bank": 100000, "event_transfers": 0}],
        "chips": [
            {"name": "wildcard", "played": False},
            {"name": "freehit", "played": True},
        ],
    }
    bank, ft, chips = _extract_my_team_state(data, 18)
    assert bank == 10000.0
    assert chips == [
        {"name": "wildcard", "played": False},
        {"name": "freehit", "played": True},
    ]


def test_extract_my_team_state_no_entry_history_defaults() -> None:
    """Missing entry_history still yields a bank and default free_transfers."""
    from fplbot.agent.orchestrator import _extract_my_team_state

    data = {"chips": []}
    bank, ft, chips = _extract_my_team_state(data, 18)
    assert bank == 0.0
    assert ft == 1
    assert chips == []


def test_parse_event_deadline_accepts_iso_string() -> None:
    """Regression test for the live #21 crash: deadline_time is an ISO
    string from FPL, not a unix epoch — fromtimestamp() must not be called
    on it directly."""
    deadline = _parse_event_deadline(
        {"deadline_time": "2026-12-26T11:00:00Z", "deadline_time_epoch": 1798282800}
    )
    assert deadline is not None
    assert deadline.hour == 11
    assert deadline.minute == 0
    assert str(deadline.tzinfo) == "UTC"


def test_parse_event_deadline_accepts_epoch_int() -> None:
    deadline = _parse_event_deadline({"deadline_time_epoch": 1798282800})
    assert deadline is not None
    assert deadline.hour == 11
    assert str(deadline.tzinfo) == "UTC"


def test_parse_event_deadline_missing_returns_none() -> None:
    assert _parse_event_deadline({}) is None
    assert _parse_event_deadline({"deadline_time": None}) is None


def test_run_no_gameweek_string_deadline_past_switches_to_next_gw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """run(gameweek=None) with string deadline_time whose current GW deadline
    has already passed switches to next_gw instead of crashing (issue #21)."""
    last_run = tmp_path / "last_run.json"
    journal = tmp_path / "journal.md"
    plan_json = tmp_path / "plan.json"
    plan_md = tmp_path / "plan.md"
    monkeypatch.setattr(orch_mod, "LAST_RUN", last_run)
    monkeypatch.setattr(orch_mod, "JOURNAL", journal)
    monkeypatch.setattr(orch_mod, "PLAN_JSON", plan_json)
    monkeypatch.setattr(orch_mod, "PLAN_MD", plan_md)
    now = datetime.now(timezone.utc)
    last_run.write_text(
        json.dumps(
            {
                "last_run": (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "gameweek": 16,
                "decisions": {"gameweek": 16},
            }
        )
    )

    from fplbot.agent.guardrails import Guardrails

    def fake_observe():
        bootstrap = {
            "events": [
                {
                    "id": 16,
                    "is_current": False,
                    "deadline_time": (now - timedelta(days=12)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
                {
                    "id": 17,
                    "is_current": True,
                    "deadline_time": (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },  # past
                {
                    "id": 18,
                    "is_next": True,
                    "deadline_time": (now + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
            ],
            "teams": [],
        }
        return bootstrap, [], FixtureMatrix([])

    def fake_orient(bootstrap, current_gw):
        return {
            "gameweek": current_gw,
            "deadline": "",
            "session_available": False,
            "squad": [],
            "bank": 100.0,
            "free_transfers": 2,
            "chips_remaining": [],
            "chips_used": [],
            "placeholder": True,
        }

    def fake_decide(matrix, bootstrap, state):
        td = TransferDecision(
            action="HOLD",
            transfers=[],
            plan=None,
            hit_cost=0,
            expected_gain_2gw=0.0,
            reason="hold: no change justified",
        )
        return None, td, []

    orch = Orchestrator(entry_id=None, guardrails=Guardrails(dry_run=False, confirm=True))
    monkeypatch.setattr(orch, "observe", fake_observe)
    monkeypatch.setattr(orch, "orient", fake_orient)
    monkeypatch.setattr(orch, "decide", fake_decide)
    draft = orch.run(gameweek=None)
    assert draft.kind == "plan"
    assert draft.gameweek == 18  # current GW deadline passed -> switch to next


def test_run_no_gameweek_string_deadline_future_stays_with_current_gw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """run(gameweek=None) with a future current-GW deadline stays with
    current_gw instead of switching to next_gw."""
    last_run = tmp_path / "last_run.json"
    journal = tmp_path / "journal.md"
    plan_json = tmp_path / "plan.json"
    plan_md = tmp_path / "plan.md"
    monkeypatch.setattr(orch_mod, "LAST_RUN", last_run)
    monkeypatch.setattr(orch_mod, "JOURNAL", journal)
    monkeypatch.setattr(orch_mod, "PLAN_JSON", plan_json)
    monkeypatch.setattr(orch_mod, "PLAN_MD", plan_md)
    now = datetime.now(timezone.utc)
    last_run.write_text(
        json.dumps(
            {
                "last_run": (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "gameweek": 16,
                "decisions": {"gameweek": 16},
            }
        )
    )

    from fplbot.agent.guardrails import Guardrails

    def fake_observe():
        bootstrap = {
            "events": [
                {
                    "id": 16,
                    "is_current": False,
                    "deadline_time": (now - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
                {
                    "id": 17,
                    "is_current": True,
                    "deadline_time": (now + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },  # future
                {
                    "id": 18,
                    "is_next": True,
                    "deadline_time": (now + timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
            ],
            "teams": [],
        }
        return bootstrap, [], FixtureMatrix([])

    def fake_orient(bootstrap, current_gw):
        return {
            "gameweek": current_gw,
            "deadline": "",
            "session_available": False,
            "squad": [],
            "bank": 100.0,
            "free_transfers": 2,
            "chips_remaining": [],
            "chips_used": [],
            "placeholder": True,
        }

    def fake_decide(matrix, bootstrap, state):
        td = TransferDecision(
            action="HOLD",
            transfers=[],
            plan=None,
            hit_cost=0,
            expected_gain_2gw=0.0,
            reason="hold: no change justified",
        )
        return None, td, []

    orch = Orchestrator(entry_id=None, guardrails=Guardrails(dry_run=False, confirm=True))
    monkeypatch.setattr(orch, "observe", fake_observe)
    monkeypatch.setattr(orch, "orient", fake_orient)
    monkeypatch.setattr(orch, "decide", fake_decide)
    draft = orch.run(gameweek=None)
    assert draft.kind == "plan"
    assert draft.gameweek == 17  # deadline not passed -> stay with current


def test_solver_failure_uses_empty_placeholder_not_phantom_squad(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Solver failure during orient() must not silently substitute a phantom
    squad (issue #27). The placeholder should be empty and placeholder=True."""
    last_run = tmp_path / "last_run.json"
    journal = tmp_path / "journal.md"
    plan_json = tmp_path / "plan.json"
    plan_md = tmp_path / "plan.md"
    monkeypatch.setattr(orch_mod, "LAST_RUN", last_run)
    monkeypatch.setattr(orch_mod, "JOURNAL", journal)
    monkeypatch.setattr(orch_mod, "PLAN_JSON", plan_json)
    monkeypatch.setattr(orch_mod, "PLAN_MD", plan_md)
    last_run.write_text(
        json.dumps(
            {
                "last_run": "2026-12-24T13:16:13Z",
                "gameweek": 16,
                "decisions": {"gameweek": 16},
            }
        )
    )

    def failing_solve(*args, **kwargs):
        raise RuntimeError("solver exploded")

    monkeypatch.setattr("fplbot.optimize.single_period.solve_single_period", failing_solve)

    from fplbot.agent.guardrails import Guardrails

    def fake_observe():
        now = datetime.now(timezone.utc)
        bootstrap = {
            "events": [
                {
                    "id": 18,
                    "is_current": True,
                    "deadline_time": (now + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
            ],
            "teams": [],
        }
        return bootstrap, [], FixtureMatrix([])

    orch = Orchestrator(entry_id=None, guardrails=Guardrails(dry_run=False, confirm=True))
    monkeypatch.setattr(orch, "observe", fake_observe)

    # Monkeypatch orient to verify the placeholder is empty when solver fails.
    original_orient = orch.orient
    called = {}

    def wrapped_orient(bootstrap, current_gw):
        state = original_orient(bootstrap, current_gw)
        called["state"] = state
        return state

    monkeypatch.setattr(orch, "orient", wrapped_orient)

    def fake_decide(matrix, bootstrap, state):
        from fplbot.agent.transfer_plan import TransferDecision

        td = TransferDecision(
            action="HOLD",
            transfers=[],
            plan=None,
            hit_cost=0,
            expected_gain_2gw=0.0,
            reason="hold",
        )
        return None, td, []

    monkeypatch.setattr(orch, "decide", fake_decide)

    draft = orch.run(gameweek=18)
    assert draft.kind == "plan"
    # Placeholder squad must be empty (not a phantom squad the user doesn't own).
    assert called["state"]["placeholder"] is True
    assert called["state"]["squad"] == []
    assert called["state"]["session_available"] is False


def test_orient_placeholder_records_why_the_real_squad_was_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A placeholder squad carries the reason it was used (surfaced by the CLI).

    No network, no browser: players/placeholder are faked, no storage_state
    exists (so the authenticated path is skipped) and the public picks
    resolver fails loudly — the state must say so.
    """
    from fplbot.agent import orchestrator as orch_mod
    from fplbot.agent import session_manager as sm
    from fplbot.agent.guardrails import Guardrails
    from fplbot.core.models import Player
    from fplbot.optimize import single_period as sp

    monkeypatch.setattr(orch_mod, "fetch_players", lambda client=None, **kw: [])
    monkeypatch.setattr(sm.SessionManager, "load_storage_state", lambda self: None)
    monkeypatch.setattr(sm.SessionManager, "close", lambda self: None)

    def failing_public_picks(players: list[Player], entry_id: int, gameweek: int):
        raise RuntimeError("Cannot resolve bank for entry 42")

    monkeypatch.setattr(orch_mod, "fetch_real_squad_state", failing_public_picks)

    class _Empty:
        squad: list[Player] = []

    monkeypatch.setattr(sp, "solve_single_period", lambda **kw: _Empty())

    orch = orch_mod.Orchestrator(entry_id=42, guardrails=Guardrails(dry_run=True))
    bootstrap = {"events": [{"id": 18, "deadline_time": _future_iso()}], "teams": []}
    state = orch.orient(bootstrap, 18)

    assert state["placeholder"] is True
    assert "public picks unavailable" in state["squad_note"]
    assert "Cannot resolve bank" in state["squad_note"]


def test_orient_without_entry_id_explains_the_placeholder(monkeypatch: pytest.MonkeyPatch) -> None:
    """No --entry-id means there is nothing to look up; the note must say so."""
    from fplbot.agent import orchestrator as orch_mod
    from fplbot.agent.guardrails import Guardrails
    from fplbot.core.models import Player
    from fplbot.optimize import single_period as sp

    monkeypatch.setattr(orch_mod, "fetch_players", lambda client=None, **kw: [])

    class _Empty:
        squad: list[Player] = []

    monkeypatch.setattr(sp, "solve_single_period", lambda **kw: _Empty())

    orch = orch_mod.Orchestrator(entry_id=None, guardrails=Guardrails(dry_run=True))
    bootstrap = {"events": [{"id": 18, "deadline_time": _future_iso()}], "teams": []}
    state = orch.orient(bootstrap, 18)

    assert state["placeholder"] is True
    assert state["squad_note"] == "no entry id supplied — placeholder squad"
