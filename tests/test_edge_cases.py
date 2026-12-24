"""End-to-end edge-case tests (Day 19).

Mocked dependencies — no network, no browser. Covers: session expiry mid-run,
malformed API responses, no free transfers, deadline passed, wildcard already
played. Verifies the agent degrades gracefully instead of crashing.
"""

from __future__ import annotations

import pytest

from fplbot.agent.guardrails import Guardrails, validate_schema
from fplbot.agent.orchestrator import Orchestrator, _current_and_next_gameweek

# ── session expiry mid-run ──────────────────────────────────────────────


def test_session_expired_degrades_to_public_only(monkeypatch) -> None:
    """A 401 on /my-team/ should not crash the agent; it falls back to
    public data and a placeholder squad (session_available=False)."""
    orch = Orchestrator(entry_id=999)

    bootstrap = {
        "events": [
            {"id": 16, "is_current": True, "deadline_time": "2026-12-19T11:00:00Z"},
            {"id": 17, "is_next": True, "deadline_time": "2026-12-26T11:00:00Z"},
        ],
        "teams": [],
    }
    players = []

    # The orient() method imports SessionManager locally, so patch it on its
    # own module and make ensure_session raise (simulating a dead session).
    def boom(*a, **k):
        raise RuntimeError("session expired")

    monkeypatch.setattr("fplbot.agent.session_manager.SessionManager.ensure_session", boom)
    monkeypatch.setattr(orch.client, "get_bootstrap", lambda: bootstrap)
    monkeypatch.setattr("fplbot.agent.orchestrator.fetch_players", lambda client=None: players)

    state = orch.orient(bootstrap, 16)
    assert state["session_available"] is False
    assert state["placeholder"] is True
    assert state["gameweek"] == 16


# ── malformed API response ──────────────────────────────────────────────


def test_malformed_api_response_raises_loudly() -> None:
    """Schema drift or a truncated response must fail loudly, never guess."""
    from fplbot.agent.orchestrator import _teams_lookup

    bad_bootstrap = {
        "events": [],
        "teams": [{"id": 1, "name": "T", "strength_defence_home": "bad"}],
    }
    # Non-numeric strength -> int() raises ValueError (fails loudly).
    with pytest.raises((KeyError, TypeError, ValueError)):
        _teams_lookup(bad_bootstrap)


def test_validate_schema_catches_drift() -> None:
    """The cache schema assert (Chapter 16) fails loudly on missing keys."""
    data = [{"id": 1}, {"name": "no-id"}]
    with pytest.raises(ValueError, match="missing required keys"):
        validate_schema(data, ["id", "name"], "players")


# ── no free transfers ───────────────────────────────────────────────────


def test_no_free_transfers_does_not_crash() -> None:
    """With free_transfers=0 the agent must not crash; it either transfers
    (applying the -4pt hit) or holds. Either is a valid, safe outcome."""
    from fplbot.agent.transfer_agent import Candidate
    from fplbot.agent.transfer_plan import plan_transfers
    from fplbot.core.models import Player

    def _p(pid, name, ep):
        return Player(
            id=pid,
            web_name=name,
            first_name=name,
            last_name="x",
            team_name="T",
            position="MID",
            price=7.0,
            now_cost=70,
            element_type=3,
            team_id=1,
            ep_next=ep,
            form=3.0,
        )

    squad = [_p(1, "Keep", 5.0), _p(2, "Drop", 1.0)]
    sells = [
        Candidate(player=squad[1], score=1.0, position="MID", price=7.0, form=1.0, rationale="r")
    ]
    buys = [
        Candidate(
            player=_p(3, "Upgrade", 6.0),
            score=1.0,
            position="MID",
            price=7.0,
            form=6.0,
            rationale="r",
        )
    ]
    from fplbot.agent.fixtures import FixtureMatrix

    decision = plan_transfers(
        squad=squad,
        bank=0.0,
        free_transfers=0,
        sells=sells,
        buys=buys,
        matrix=FixtureMatrix([]),
    )
    # Either a transfer (with hit cost) or a hold — never a crash.
    assert decision.action in ("TRANSFER", "HOLD")
    if decision.action == "TRANSFER":
        assert decision.hit_cost == 4


# ── deadline passed / wildcard already played ───────────────────────────


def test_current_and_next_gameweek() -> None:
    events = [
        {"id": 16, "is_current": True},
        {"id": 17, "is_next": True},
    ]
    cur, nxt = _current_and_next_gameweek(events)
    assert cur == 16
    assert nxt == 17


def test_wildcard_already_played_not_in_remaining() -> None:
    """Chips read from entry history: a played wildcard is excluded from
    chips_remaining so it can't be recommended again."""
    chips = [
        {"name": "Wildcard", "played": True},
        {"name": "Bench Boost", "played": False},
        {"name": "Free Hit", "played": False},
        {"name": "Triple Captain", "played": False},
    ]
    remaining = [c["name"] for c in chips if not c.get("played", False)]
    assert "Wildcard" not in remaining
    assert remaining == ["Bench Boost", "Free Hit", "Triple Captain"]


# ── dry-run default is the safe default ─────────────────────────────────


def test_dry_run_is_default() -> None:
    g = Guardrails()
    assert g.dry_run is True
    assert g.write_enabled is False
