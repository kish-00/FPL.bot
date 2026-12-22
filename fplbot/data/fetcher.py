"""Data fetching from the FPL API and local caches.

Uses the Cloudflare Worker data pipeline as the primary source,
with automatic fallback to the direct FPL API.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from loguru import logger

from fplbot.config import settings
from fplbot.core.models import Fixture, Gameweek, Player
from fplbot.data.cloudflare import get_cloudflare_client


class FPLClient:
    """Client for the official Fantasy Premier League API.

    Handles rate-limiting, retries, and caching of bootstrap/static data.
    """

    def __init__(
        self,
        base_url: str | None = None,
        timeout: int = 30,
        cache_dir: Path | None = None,
    ) -> None:
        self.base_url = base_url or settings.fpl_api_base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "fplbot/0.1.0"})
        self.cache_dir = cache_dir or settings.cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._bootstrap_cache: dict[str, Any] | None = None

    def _cache_path(self, endpoint: str) -> Path:
        safe = endpoint.strip("/").replace("/", "_").replace("{", "").replace("}", "")
        return self.cache_dir / f"{safe}.json"

    def _get(self, endpoint: str, use_cache: bool = True, cache_ttl: int = 3600) -> dict[str, Any]:
        url = f"{self.base_url}{endpoint}"
        cache_file = self._cache_path(endpoint)

        if use_cache and cache_file.exists():
            age = time.time() - cache_file.stat().st_mtime
            if age < cache_ttl:
                logger.debug("Cache hit: {endpoint} ({age:.0f}s old)", endpoint=endpoint, age=age)
                return json.loads(cache_file.read_text())

        logger.info("Fetching {url}", url=url)
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()

        try:
            cache_file.write_text(json.dumps(data))
        except OSError:
            logger.warning("Could not write cache for {endpoint}", endpoint=endpoint)

        return data

    def get_bootstrap(self) -> dict[str, Any]:
        """Fetch full bootstrap-static data (players, teams, types, gameweeks, fixtures)."""
        if self._bootstrap_cache is not None:
            return self._bootstrap_cache
        data = self._get(settings.bootstrap_endpoint)
        self._bootstrap_cache = data
        return data

    def get_fixtures(self) -> list[dict[str, Any]]:
        """Fetch all fixtures."""
        return self._get(settings.fixtures_endpoint)

    def get_element_summary(self, element_id: int) -> dict[str, Any]:
        """Fetch per-player history (fixtures, history, history_past)."""
        endpoint = settings.element_summary_endpoint.format(element_id=element_id)
        return self._get(endpoint, use_cache=True, cache_ttl=86400)

    def refresh_bootstrap(self) -> dict[str, Any]:
        """Force-refresh bootstrap data, bypassing cache."""
        self.get_bootstrap.cache_clear()
        return self.get_bootstrap()


def bootstrap_to_dataframes(
    bootstrap: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Convert raw bootstrap JSON into (elements, teams, element_types) DataFrames."""
    elements = pd.DataFrame(bootstrap["elements"])
    teams = pd.DataFrame(bootstrap["teams"])
    types = pd.DataFrame(bootstrap["element_types"])
    return elements, teams, types


def fetch_players(client: FPLClient | None = None) -> list[Player]:
    """Fetch all players from the FPL API and return as Player models.

    Uses the Cloudflare Worker as primary source, falls back to direct FPL API.
    """
    cf_client = get_cloudflare_client()
    bootstrap = cf_client.get_bootstrap()

    if bootstrap:
        # Bootstrap has elements, teams, and element_types - use directly
        elements, teams, types = bootstrap_to_dataframes(bootstrap)

        teams_map = teams.set_index("id")["name"].to_dict()
        type_map = types.set_index("id")["singular_name_short"].to_dict()
        # FPL API returns 'GKP' for goalkeepers; normalise to 'GK' for our models.
        position_aliases = {"GKP": "GK"}

        def _int_or_none(val) -> int | None:
            """Safely convert a possibly-NaN value to int or None."""
            try:
                v = float(val)
            except (TypeError, ValueError):
                return None
            if v != v:  # NaN check
                return None
            return int(v)

        def _float_or_none(val) -> float:
            """Safely convert a possibly-NaN value to float, defaulting to 0.0."""
            try:
                v = float(val)
            except (TypeError, ValueError):
                return 0.0
            if v != v:  # NaN check
                return 0.0
            return v

        players: list[Player] = []
        for _, row in elements.iterrows():
            pos = type_map.get(row["element_type"], "UNK")
            pos = position_aliases.get(pos, pos)
            players.append(
                Player(
                    id=int(row["id"]),
                    web_name=row["web_name"],
                    first_name=row["first_name"],
                    last_name=row["second_name"],
                    team_name=teams_map.get(int(row["team"]), "Unknown"),
                    position=pos,  # type: ignore[arg-type]
                    price=round(_float_or_none(row["now_cost"]) / 10, 1),
                    now_cost=int(_float_or_none(row["now_cost"])),
                    element_type=int(row["element_type"]),
                    team_id=int(row["team"]),
                    status=str(row.get("status", "a")),
                    chance_of_playing_next_round=_int_or_none(
                        row.get("chance_of_playing_next_round")
                    ),
                    chance_of_playing_this_round=_int_or_none(
                        row.get("chance_of_playing_this_round")
                    ),
                    selected_by_percent=_float_or_none(row.get("selected_by_percent", 0.0)),
                    form=_float_or_none(row.get("form", 0.0)),
                    points_per_game=_float_or_none(row.get("points_per_game", 0.0)),
                    ict_index=_float_or_none(row.get("ict_index", 0.0)),
                    ep_this=_float_or_none(row.get("ep_this", 0.0)),
                    ep_next=_float_or_none(row.get("ep_next", 0.0)),
                    minutes=int(_float_or_none(row.get("minutes", 0))),
                    goals_scored=int(_float_or_none(row.get("goals_scored", 0))),
                    assists=int(_float_or_none(row.get("assists", 0))),
                    clean_sheets=int(_float_or_none(row.get("clean_sheets", 0))),
                    goals_conceded=int(_float_or_none(row.get("goals_conceded", 0))),
                    bonus=int(_float_or_none(row.get("bonus", 0))),
                    bps=int(_float_or_none(row.get("bps", 0))),
                    influence=_float_or_none(row.get("influence", 0.0)),
                    creativity=_float_or_none(row.get("creativity", 0.0)),
                    threat=_float_or_none(row.get("threat", 0.0)),
                    transfers_in=int(_float_or_none(row.get("transfers_in", 0))),
                    transfers_out=int(_float_or_none(row.get("transfers_out", 0))),
                    transfers_in_event=int(_float_or_none(row.get("transfers_in_event", 0))),
                    transfers_out_event=int(_float_or_none(row.get("transfers_out_event", 0))),
                    news=str(row.get("news", "") or ""),
                    news_dt=str(row.get("news_dt", "")) if row.get("news_dt") else None,
                    cost_change_start=_float_or_none(row.get("cost_change_start", 0.0)),
                    cost_change_event=_float_or_none(row.get("cost_change_event", 0.0)),
                )
            )
        return players

    # Fall back to direct FPL API
    client = client or FPLClient()
    bootstrap = client.get_bootstrap()
    elements, teams, types = bootstrap_to_dataframes(bootstrap)

    teams_map = teams.set_index("id")["name"].to_dict()
    type_map = types.set_index("id")["singular_name_short"].to_dict()
    position_aliases = {"GKP": "GK"}

    def _int_or_none_fb(val) -> int | None:
        try:
            v = float(val)
        except (TypeError, ValueError):
            return None
        if v != v:
            return None
        return int(v)

    def _float_or_none_fb(val) -> float:
        try:
            v = float(val)
        except (TypeError, ValueError):
            return 0.0
        if v != v:
            return 0.0
        return v

    players: list[Player] = []
    for _, row in elements.iterrows():
        pos = type_map.get(row["element_type"], "UNK")
        pos = position_aliases.get(pos, pos)
        players.append(
            Player(
                id=int(row["id"]),
                web_name=row["web_name"],
                first_name=row["first_name"],
                last_name=row["second_name"],
                team_name=teams_map.get(int(row["team"]), "Unknown"),
                position=pos,  # type: ignore[arg-type]
                price=round(_float_or_none_fb(row["now_cost"]) / 10, 1),
                now_cost=int(_float_or_none_fb(row["now_cost"])),
                element_type=int(row["element_type"]),
                team_id=int(row["team"]),
                status=str(row.get("status", "a")),
                chance_of_playing_next_round=_int_or_none_fb(
                    row.get("chance_of_playing_next_round")
                ),
                chance_of_playing_this_round=_int_or_none_fb(
                    row.get("chance_of_playing_this_round")
                ),
                selected_by_percent=_float_or_none_fb(row.get("selected_by_percent", 0.0)),
                form=_float_or_none_fb(row.get("form", 0.0)),
                points_per_game=_float_or_none_fb(row.get("points_per_game", 0.0)),
                ict_index=_float_or_none_fb(row.get("ict_index", 0.0)),
                ep_this=_float_or_none_fb(row.get("ep_this", 0.0)),
                ep_next=_float_or_none_fb(row.get("ep_next", 0.0)),
                minutes=int(_float_or_none_fb(row.get("minutes", 0))),
                goals_scored=int(_float_or_none_fb(row.get("goals_scored", 0))),
                assists=int(_float_or_none_fb(row.get("assists", 0))),
                clean_sheets=int(_float_or_none_fb(row.get("clean_sheets", 0))),
                goals_conceded=int(_float_or_none_fb(row.get("goals_conceded", 0))),
                bonus=int(_float_or_none_fb(row.get("bonus", 0))),
                bps=int(_float_or_none_fb(row.get("bps", 0))),
                influence=_float_or_none_fb(row.get("influence", 0.0)),
                creativity=_float_or_none_fb(row.get("creativity", 0.0)),
                threat=_float_or_none_fb(row.get("threat", 0.0)),
                transfers_in=int(_float_or_none_fb(row.get("transfers_in", 0))),
                transfers_out=int(_float_or_none_fb(row.get("transfers_out", 0))),
                transfers_in_event=int(_float_or_none_fb(row.get("transfers_in_event", 0))),
                transfers_out_event=int(_float_or_none_fb(row.get("transfers_out_event", 0))),
                news=str(row.get("news", "") or ""),
                news_dt=str(row.get("news_dt", "")) if row.get("news_dt") else None,
                cost_change_start=_float_or_none_fb(row.get("cost_change_start", 0.0)),
                cost_change_event=_float_or_none_fb(row.get("cost_change_event", 0.0)),
            )
        )
    return players


def fetch_gameweeks(client: FPLClient | None = None) -> list[Gameweek]:
    """Fetch all gameweeks from the FPL API.

    Uses the Cloudflare Worker as primary source, falls back to direct FPL API.
    """
    cf_client = get_cloudflare_client()
    events = cf_client.get_gameweeks()

    if events:
        gameweeks: list[Gameweek] = []
        for ev in events:
            gameweeks.append(
                Gameweek(
                    id=int(ev["id"]),
                    name=str(ev.get("name", f"GW{ev['id']}")),
                    deadline_time=str(ev["deadline_time"]),
                    is_current=bool(ev.get("is_current", False)),
                    is_next=bool(ev.get("is_next", False)),
                    is_previous=bool(ev.get("is_previous", False)),
                    average_entry_score=int(ev.get("average_entry_score", 0) or 0),
                )
            )
        return gameweeks

    # Fall back to direct FPL API
    client = client or FPLClient()
    bootstrap = client.get_bootstrap()
    events = bootstrap.get("events", [])
    gameweeks: list[Gameweek] = []
    for ev in events:
        gameweeks.append(
            Gameweek(
                id=int(ev["id"]),
                name=str(ev.get("name", f"GW{ev['id']}")),
                deadline_time=str(ev["deadline_time"]),
                is_current=bool(ev.get("is_current", False)),
                is_next=bool(ev.get("is_next", False)),
                is_previous=bool(ev.get("is_previous", False)),
                average_entry_score=int(ev.get("average_entry_score", 0) or 0),
            )
        )
    return gameweeks


def fetch_fixtures(client: FPLClient | None = None) -> list[Fixture]:
    """Fetch all fixtures from the FPL API.

    Uses the Cloudflare Worker as primary source, falls back to direct FPL API.
    """
    cf_client = get_cloudflare_client()
    raw = cf_client.get_fixtures()

    if raw:
        fixtures: list[Fixture] = []
        for fx in raw:
            fixtures.append(
                Fixture(
                    id=int(fx["id"]),
                    gameweek=int(fx["event"]),
                    team_h=int(fx["team_h"]),
                    team_a=int(fx["team_a"]),
                    team_h_score=(
                        int(fx["team_h_score"]) if fx.get("team_h_score") is not None else None
                    ),
                    team_a_score=(
                        int(fx["team_a_score"]) if fx.get("team_a_score") is not None else None
                    ),
                    finished=bool(fx.get("finished", False)),
                    kickoff_time=str(fx["kickoff_time"]) if fx.get("kickoff_time") else None,
                    difficulty_h=(
                        int(fx["difficulty_h"]) if fx.get("difficulty_h") is not None else None
                    ),
                    difficulty_a=(
                        int(fx["difficulty_a"]) if fx.get("difficulty_a") is not None else None
                    ),
                )
            )
        return fixtures

    # Fall back to direct FPL API
    client = client or FPLClient()
    raw = client.get_fixtures()
    fixtures: list[Fixture] = []
    for fx in raw:
        fixtures.append(
            Fixture(
                id=int(fx["id"]),
                gameweek=int(fx["event"]),
                team_h=int(fx["team_h"]),
                team_a=int(fx["team_a"]),
                team_h_score=(
                    int(fx["team_h_score"]) if fx.get("team_h_score") is not None else None
                ),
                team_a_score=(
                    int(fx["team_a_score"]) if fx.get("team_a_score") is not None else None
                ),
                finished=bool(fx.get("finished", False)),
                kickoff_time=str(fx["kickoff_time"]) if fx.get("kickoff_time") else None,
                difficulty_h=(
                    int(fx["difficulty_h"]) if fx.get("difficulty_h") is not None else None
                ),
                difficulty_a=(
                    int(fx["difficulty_a"]) if fx.get("difficulty_a") is not None else None
                ),
            )
        )
    return fixtures
