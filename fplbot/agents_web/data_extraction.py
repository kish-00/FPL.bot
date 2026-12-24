"""Data extraction from FPL website and API.

Provides functions to extract player, fixture, and squad data
from the FPL website via browser automation or direct API calls.
"""

from __future__ import annotations

from typing import Optional

from fplbot.data.fetcher import fetch_players, fetch_fixtures, fetch_gameweeks
from fplbot.core.models import Player, Fixture


def extract_players_from_api() -> list[Player]:
    """Extract player data from FPL API (preferred over scraping).

    Returns list of Player models from the official FPL API.
    """
    return fetch_players()


def extract_fixtures_from_api() -> list[Fixture]:
    """Extract fixture data from FPL API."""
    return fetch_fixtures()


def extract_gameweeks_from_api() -> list:
    """Extract gameweek data from FPL API."""
    return fetch_gameweeks()


def extract_squad_from_browser(browser) -> list[dict]:
    """Extract current squad from FPL website via browser automation.

    Args:
        browser: FPLBrowser instance already navigated to squad page.

    Returns:
        list of player dicts in current squad.
    """
    from fplbot.agents_web.fpl_navigation import extract_player_data
    import asyncio

    return asyncio.run(extract_player_data(browser))
