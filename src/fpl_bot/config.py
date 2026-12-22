"""Configuration for FPL.bot.

Loads settings from environment variables (via .env) with sensible defaults.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover - python-dotenv optional
    pass


@dataclass(frozen=True)
class FPLConfig:
    """Runtime configuration for the FPL bot.

    Environment variables override the defaults below. Reads happen in
    ``__post_init__`` so that ``monkeypatch.setenv`` (or process env
    changes) take effect at instantiation time.
    """

    api_base_url: str = "https://fantasy.premierleague.com/api"
    request_timeout: int = 30
    solver: str = "cbc"
    budget: float = 100.0
    max_gw: int = 38
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "api_base_url", os.getenv("FPL_API_BASE_URL", self.api_base_url)
        )
        object.__setattr__(
            self, "request_timeout", int(os.getenv("FPL_REQUEST_TIMEOUT", str(self.request_timeout)))
        )
        object.__setattr__(self, "solver", os.getenv("FPL_SOLVER", self.solver))
        object.__setattr__(self, "budget", float(os.getenv("FPL_BUDGET", str(self.budget))))
        object.__setattr__(self, "max_gw", int(os.getenv("FPL_MAX_GW", str(self.max_gw))))
        object.__setattr__(self, "log_level", os.getenv("FPL_LOG_LEVEL", self.log_level))

    @classmethod
    def from_env(cls) -> "FPLConfig":
        """Build config from current environment."""
        return cls()
