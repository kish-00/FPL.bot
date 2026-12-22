"""FPL data acquisition and preprocessing.

Fetches bootstrap-static data from the Fantasy Premier League API and
merges it into a player-level DataFrame ready for optimization.
"""

from __future__ import annotations

import os
from functools import lru_cache

import pandas as pd
import requests

from .config import FPLConfig


@lru_cache(maxsize=1)
def fetch_bootstrap(config: FPLConfig | None = None) -> dict:
    """Fetch bootstrap-static from the FPL API.

    Returns the raw JSON response as a dict. Results are cached for the
    lifetime of the process.
    """
    if config is None:
        config = FPLConfig()
    url = f"{config.api_base_url}/bootstrap-static/"
    resp = requests.get(url, timeout=config.request_timeout)
    resp.raise_for_status()
    return resp.json()


@lru_cache(maxsize=1)
def get_merged_data(config: FPLConfig | None = None) -> dict:
    """Build the merged player/team/type lookup used by optimizers.

    Mirrors the logic from notebooks/single_period.ipynb:
    - Fetches elements, teams, element_types from bootstrap-static
    - Merges elements with teams on team id
    - Returns merged_data, team_data, type_data, and next_gw

    Note: next_gw detection assumes a local review file naming convention.
    If no review file is present, next_gw defaults to 1.
    """
    if config is None:
        config = FPLConfig()

    raw = fetch_bootstrap(config)

    elements = pd.DataFrame(raw["elements"])
    teams = pd.DataFrame(raw["teams"])
    types = pd.DataFrame(raw["element_types"]).set_index("id")

    # Merge players with their team info
    merged = elements.merge(
        teams,
        left_on="team",
        right_on="id",
        suffixes=("_player", "_team"),
    )

    next_gw = 1
    # Attempt to read a local review file to infer the next gameweek
    review_path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "fplreview.csv")
    if os.path.exists(review_path):
        review_data = pd.read_csv(review_path)
        review_data["review_id"] = review_data.index + 1
        merged = merged.merge(
            review_data,
            left_on="id_player",
            right_on="review_id",
        )
        gw_cols = [c for c in review_data.columns if "_" in c]
        if gw_cols:
            next_gw = int(gw_cols[5].split("_")[0]) if len(gw_cols) > 5 else 1
        merged = merged.set_index("id_player")
    else:
        merged = merged.set_index("id_player")

    return {
        "merged_data": merged,
        "team_data": teams,
        "type_data": types,
        "next_gw": next_gw,
    }
