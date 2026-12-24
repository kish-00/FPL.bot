"""FPL website navigation helpers for Playwright automation.

Provides functions to navigate key pages on fantasy.premierleague.com
and extract data from the DOM.
"""

from __future__ import annotations

from typing import Optional

from fplbot.agents_web.playwright_client import FPLBrowser


async def navigate_to_homepage(browser: FPLBrowser) -> None:
    """Navigate to the FPL homepage."""
    await browser.goto("https://fantasy.premierleague.com/")


async def navigate_to_squad(browser: FPLBrowser, entry_id: Optional[int] = None) -> None:
    """Navigate to the squad page.

    Args:
        entry_id: Optional FPL entry ID. If None, navigates to default squad view.
    """
    if entry_id:
        url = f"https://fantasy.premierleague.com/entry/{entry_id}/squad"
    else:
        url = "https://fantasy.premierleague.com/squad"
    await browser.goto(url)


async def navigate_to_transfers(browser: FPLBrowser, entry_id: Optional[int] = None) -> None:
    """Navigate to the transfers page."""
    if entry_id:
        url = f"https://fantasy.premierleague.com/entry/{entry_id}/transfers"
    else:
        url = "https://fantasy.premierleague.com/transfers"
    await browser.goto(url)


async def navigate_to_chips(browser: FPLBrowser) -> None:
    """Navigate to the chips page."""
    await browser.goto("https://fantasy.premierleague.com/chips")


async def extract_player_data(browser: FPLBrowser) -> list[dict]:
    """Extract player data from the current FPL page.

    Returns list of player dicts with name, position, price, form, team.
    Note: CSS selectors may need adjustment as FPL website structure changes.
    """
    players = []

    # Wait for player elements to load
    try:
        await browser.wait_for_selector(".p-player, .ism-player, .tableBodyRow", timeout=10000)
    except Exception:
        # Fallback: try API extraction instead
        return await _extract_via_api(browser)

    player_elements = await browser.query_selector_all(".p-player, .ism-player, .tableBodyRow")

    for element in player_elements:
        try:
            name_el = await element.query_selector(".ism-name, .player-name, .name")
            position_el = await element.query_selector(".ism-position, .position")
            price_el = await element.query_selector(".ism-price, .price")
            team_el = await element.query_selector(".ism-team, .team-name")

            name = await name_el.text_content() if name_el else "Unknown"
            position = await position_el.text_content() if position_el else "UNK"
            price_text = await price_el.text_content() if price_el else "0.0"
            team = await team_el.text_content() if team_el else "Unknown"

            # Parse price (remove £ symbol)
            price = float(price_text.replace("£", "").replace("m", "").strip()) if price_text else 0.0

            players.append({
                "name": name.strip() if name else "Unknown",
                "position": position.strip() if position else "UNK",
                "price": price,
                "team": team.strip() if team else "Unknown",
            })
        except Exception:
            continue

    return players


async def _extract_via_api(browser: FPLBrowser) -> list[dict]:
    """Fallback: extract player data via FPL API endpoint."""
    import json

    # Try to access the bootstrap-static API directly through the page context
    data = await browser.evaluate("""
        async () => {
            const response = await fetch('https://fantasy.premierleague.com/api/bootstrap-static/');
            return await response.json();
        }
    """)

    if not data or "elements" not in data:
        return []

    players = []
    for elem in data["elements"][:20]:  # Limit for demo
        players.append({
            "name": elem.get("web_name", "Unknown"),
            "position": elem.get("element_type", 1),
            "price": elem.get("now_cost", 0) / 10.0,
            "team": elem.get("team", 0),
            "form": elem.get("form", 0.0),
        })

    return players
