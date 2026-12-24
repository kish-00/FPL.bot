"""Agent guardrails and reliability (Day 16).

Means the agent is safe to leave alone:

- **Dry-run default:** every run computes and explains a plan without writing
  anything to FPL. Write actions require explicit confirm mode.
- **Rate limiting:** at least one second between remote calls; cache-first.
- **Retries with backoff** on transient remote failures.
- **Schema validation:** assert expected keys on API responses; fail loudly
  on drift rather than guessing.
- **Structured logging:** every decision and its rationale is logged so runs
  are auditable and idempotent.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

import requests

logger = logging.getLogger("fplbot.guardrails")

# ---- dry-run / confirm mode --------------------------------------------

DRY_RUN_DEFAULT = True
CONFIRM_FLAG = "--confirm"  # CLI flag required to enable write actions


class ConfirmRequiredError(RuntimeError):
    """Raised when a write action is attempted without confirm mode."""


class Guardrails:
    """Runtime guardrails for the agent.

    Args:
        dry_run: When True (default), no writes are permitted.
        confirm: When True, write actions are permitted (explicit opt-in).
        min_interval: Minimum seconds between remote calls.
        max_retries: Number of retry attempts for transient failures.
        backoff_base: Base seconds for exponential backoff.
    """

    def __init__(
        self,
        dry_run: bool = DRY_RUN_DEFAULT,
        confirm: bool = False,
        min_interval: float = 1.0,
        max_retries: int = 3,
        backoff_base: float = 1.0,
    ) -> None:
        self.dry_run = dry_run
        self.confirm = confirm
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self._last_remote_call: float = 0.0

    @property
    def write_enabled(self) -> bool:
        """Writes are only enabled when not in dry-run AND confirm is set."""
        return (not self.dry_run) and self.confirm

    def require_confirm(self, action: str) -> None:
        """Raise unless a write is explicitly confirmed and not dry-run."""
        if self.dry_run:
            raise ConfirmRequiredError(
                f"{action}: dry-run is enabled; writes are disabled. "
                f"Use {CONFIRM_FLAG} after reviewing the plan."
            )
        if not self.confirm:
            raise ConfirmRequiredError(
                f"{action}: confirm mode is required for writes."
            )

    # ---- rate limiting -----------------------------------------------------

    def wait_for_rate_limit(self) -> None:
        """Block until at least min_interval seconds have passed since the
        last remote call, then record this call."""
        elapsed = time.time() - self._last_remote_call
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_remote_call = time.time()

    # ---- retries with backoff ----------------------------------------------

    def retry(self, func: Callable[[], Any], label: str = "remote call") -> Any:
        """Call func, retrying with exponential backoff on transient failure.

        Non-transient failures (e.g. 4xx) are re-raised immediately.
        """
        last_exc: BaseException | None = None
        for attempt in range(1, self.max_retries + 1):
            try:  # noqa: PERF203 -- retry loop intentionally wraps each attempt
                return func()
            except requests.HTTPError as exc:  # noqa: PERF203
                status = exc.response.status_code if exc.response else 0
                last_exc = exc
                # 4xx = client error, don't retry; 5xx = server error, retry.
                if 400 <= status < 500:
                    raise
                if attempt == self.max_retries:
                    break
                wait = self.backoff_base * (2 ** (attempt - 1))
                logger.warning(
                    "%s failed (HTTP %s), retry %s/%s in %ss",
                    label, status, attempt, self.max_retries, wait,
                )
                time.sleep(wait)
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    break
                wait = self.backoff_base * (2 ** (attempt - 1))
                logger.warning(
                    "%s network error (%s), retry %s/%s in %ss",
                    label, exc, attempt, self.max_retries, wait,
                )
                time.sleep(wait)
        assert last_exc is not None
        raise last_exc

    # ---- structured decision logging --------------------------------------

    def log_decision(self, gameweek: int, decision: dict) -> None:
        """Log a structured decision with its rationale (audit trail)."""
        entry = {
            "timestamp": time.time(),
            "gameweek": gameweek,
            "dry_run": self.dry_run,
            "confirm": self.confirm,
            **decision,
        }
        logger.info("DECISION {gameweek}: {decision}", gameweek=gameweek, decision=entry)


T = TypeVar("T")


def validate_schema(data: Any, required_keys: list[str], label: str) -> Any:
    """Assert that a dict (or list of dicts) carries the required keys.

    Fails loudly on schema drift rather than guessing at missing data.
    """
    if isinstance(data, list):
        for i, item in enumerate(data):
            if isinstance(item, dict):
                missing = [k for k in required_keys if k not in item]
                if missing:
                    raise ValueError(
                        f"{label} item {i} missing required keys: {missing}"
                    )
    elif isinstance(data, dict):
        missing = [k for k in required_keys if k not in data]
        if missing:
            raise ValueError(f"{label} missing required keys: {missing}")
    return data


def load_json(path: Path) -> Any:
    """Load JSON from disk, returning None if absent or invalid (offline-safe)."""
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
