"""Browser automation layer for FPL.bot agentic web agents.

Uses Playwright to navigate the Fantasy Premier League website,
extract data, and interact with the UI autonomously.
"""

__all__ = [
    "FPLBrowser",
    "extract_player_data",
    "navigate_to_squad",
]

from fplbot.agents_web.playwright_client import FPLBrowser
from fplbot.agents_web.fpl_navigation import navigate_to_squad, extract_player_data
