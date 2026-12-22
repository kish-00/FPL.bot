"""Data package — FPL API fetching and local data loading."""

from fplbot.data.cloudflare import CloudflareClient, get_cloudflare_client
from fplbot.data.fetcher import (
    FPLClient,
    bootstrap_to_dataframes,
    fetch_fixtures,
    fetch_gameweeks,
    fetch_players,
)

__all__ = [
    "CloudflareClient",
    "FPLClient",
    "bootstrap_to_dataframes",
    "fetch_fixtures",
    "fetch_gameweeks",
    "fetch_players",
    "get_cloudflare_client",
]
