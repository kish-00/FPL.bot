"""Agentic web agents for FPL.bot - Open Agentic Web Challenge Entry.

This module contains autonomous agents for:
- Draft squad selection
- Transfer recommendations
- Chip timing optimization
- Captain selection
"""

__all__ = [
    "draft_agent",
    "transfer_agent",
    "chip_agent",
    "captain_agent",
]

from fplbot.agents.draft_agent import draft_agent
from fplbot.agents.transfer_agent import recommend_transfers
from fplbot.agents.chip_agent import optimize_chip_timing
from fplbot.agents.captain_agent import recommend_captain
