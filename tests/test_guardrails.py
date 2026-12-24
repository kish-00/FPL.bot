"""Tests for agent guardrails (Day 16).

Offline — verifies dry-run/confirm logic, rate limiting, retries, and
schema validation without any network or browser.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
import requests

from fplbot.agent.guardrails import (
    ConfirmRequiredError,
    Guardrails,
    validate_schema,
)


def test_dry_run_blocks_writes() -> None:
    g = Guardrails(dry_run=True, confirm=False)
    assert g.write_enabled is False
    with pytest.raises(ConfirmRequiredError):
        g.require_confirm("save_transfers")


def test_confirm_mode_enables_writes() -> None:
    g = Guardrails(dry_run=False, confirm=True)
    assert g.write_enabled is True
    g.require_confirm("save_transfers")  # should not raise


def test_confirm_false_blocks_writes_even_not_dry_run() -> None:
    g = Guardrails(dry_run=False, confirm=False)
    assert g.write_enabled is False
    with pytest.raises(ConfirmRequiredError):
        g.require_confirm("play_chip")


def test_rate_limit_spaces_calls(tmp_path: Path) -> None:
    g = Guardrails(min_interval=0.5)
    t0 = time.time()
    g.wait_for_rate_limit()
    g.wait_for_rate_limit()  # second call should wait
    elapsed = time.time() - t0
    assert elapsed >= 0.5, f"rate limit not enforced: {elapsed:.3f}s"


def test_retry_succeeds_after_transient_failures() -> None:
    g = Guardrails(max_retries=3, backoff_base=0.01)
    state = {"calls": 0}

    def flaky():
        state["calls"] += 1
        if state["calls"] < 3:
            raise requests.ConnectionError("blip")
        return "ok"

    assert g.retry(flaky, "test") == "ok"
    assert state["calls"] == 3


def test_retry_raises_on_persistent_failure() -> None:
    g = Guardrails(max_retries=2, backoff_base=0.01)

    def always_fail():
        raise requests.ConnectionError("down")

    with pytest.raises(requests.ConnectionError):
        g.retry(always_fail, "test")


def test_retry_does_not_retry_4xx() -> None:
    g = Guardrails(max_retries=3, backoff_base=0.01)
    resp = requests.Response()
    resp.status_code = 400
    resp._content = b"{}"

    def bad_request():
        raise requests.HTTPError("bad", response=resp)

    with pytest.raises(requests.HTTPError):
        g.retry(bad_request, "test")


def test_validate_schema_detects_missing_keys() -> None:
    data = [{"id": 1}, {"id": 2, "name": "b"}]
    with pytest.raises(ValueError, match="missing required keys"):
        validate_schema(data, ["id", "name"], "players")

    # Valid data passes through unchanged.
    valid = [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}]
    assert validate_schema(valid, ["id", "name"], "players") == valid


def test_load_json_returns_none_when_absent(tmp_path: Path) -> None:
    from fplbot.agent.guardrails import load_json
    assert load_json(tmp_path / "nope.json") is None


def test_load_json_reads_valid(tmp_path: Path) -> None:
    from fplbot.agent.guardrails import load_json
    p = tmp_path / "x.json"
    p.write_text('{"a": 1}')
    assert load_json(p) == {"a": 1}
