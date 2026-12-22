"""Cloudflare Workers API client for FPL data.

Fetches data from the deployed Cloudflare Worker (fplbot-data-pipeline)
with automatic fallback to the direct FPL API if the Worker is unavailable.
"""

from __future__ import annotations

import os
from typing import Any, cast

import requests
from loguru import logger

from fplbot.config import settings


class CloudflareClient:
    """Client for the FPL.bot Cloudflare Worker data pipeline.

    Falls back to the direct FPL API if the Worker is unreachable.
    """

    def __init__(
        self,
        worker_url: str | None = None,
        timeout: int = 30,
        cache_ttl: int = 3600,
    ) -> None:
        self.worker_url = worker_url or os.getenv("FPLBOT_WORKER_URL", "")
        self.timeout = timeout
        self.cache_ttl = cache_ttl
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "fplbot/0.1.0"})

    def _worker_endpoint(self, path: str) -> str:
        if not self.worker_url:
            return ""
        base = self.worker_url.rstrip("/")
        return f"{base}{path}"

    def _fetch_with_fallback(
        self,
        worker_path: str,
        direct_url: str,
        cache_key: str,
        ttl: int | None = None,
    ) -> Any:
        """Try Worker first, fall back to direct FPL API."""
        ttl = ttl or self.cache_ttl

        # Try Worker
        worker_url = self._worker_endpoint(worker_path)
        if worker_url:
            try:
                logger.debug("Fetching from Worker: {url}", url=worker_url)
                resp = self.session.get(worker_url, timeout=self.timeout)
                resp.raise_for_status()
                return resp.json()
            except Exception as exc:
                logger.warning(
                    "Worker unavailable ({error}), falling back to direct FPL API", error=exc
                )

        # Fall back to direct FPL API
        logger.debug("Fetching directly from FPL: {url}", url=direct_url)
        resp = self.session.get(direct_url, timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def get_bootstrap(self) -> dict[str, Any]:
        """Get bootstrap-static data (players, teams, types, gameweeks)."""
        data = self._fetch_with_fallback(
            "/api/bootstrap",
            f"{settings.fpl_api_base_url}{settings.bootstrap_endpoint}",
            "bootstrap",
        )
        return cast(dict[str, Any], data)

    def get_players(self) -> list[dict[str, Any]]:
        """Get all players."""
        data = self._fetch_with_fallback(
            "/api/players",
            f"{settings.fpl_api_base_url}{settings.bootstrap_endpoint}",
            "players",
        )
        if isinstance(data, list):
            return cast(list[dict[str, Any]], data)
        # If Worker returned full bootstrap, extract elements
        if isinstance(data, dict):
            return cast(list[dict[str, Any]], data.get("elements", []))
        return []

    def get_fixtures(self) -> list[dict[str, Any]]:
        """Get all fixtures."""
        data = self._fetch_with_fallback(
            "/api/fixtures",
            f"{settings.fpl_api_base_url}{settings.fixtures_endpoint}",
            "fixtures",
        )
        return cast(list[dict[str, Any]], data)

    def get_gameweeks(self) -> list[dict[str, Any]]:
        """Get all gameweeks."""
        bootstrap = self._fetch_with_fallback(
            "/api/gameweeks",
            f"{settings.fpl_api_base_url}{settings.bootstrap_endpoint}",
            "gameweeks",
        )
        if isinstance(bootstrap, list):
            return cast(list[dict[str, Any]], bootstrap)
        if isinstance(bootstrap, dict):
            return cast(list[dict[str, Any]], bootstrap.get("events", []))
        return []

    def get_price_changes(self) -> dict[str, Any]:
        """Get detected price changes from the Worker."""
        data = self._fetch_with_fallback(
            "/api/price-changes",
            f"{settings.fpl_api_base_url}{settings.bootstrap_endpoint}",
            "price_changes",
            ttl=300,  # Price changes checked more frequently
        )
        return cast(dict[str, Any], data)

    def health_check(self) -> dict[str, Any]:
        """Check if the Worker is healthy."""
        if not self.worker_url:
            return {"status": "no_worker_url"}
        try:
            resp = self.session.get(
                self._worker_endpoint("/api/health"),
                timeout=5,
            )
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())
        except Exception as exc:
            return {"status": "unhealthy", "error": str(exc)}


_cf_client: CloudflareClient | None = None


def get_cloudflare_client() -> CloudflareClient:
    """Get or create a singleton CloudflareClient."""
    global _cf_client
    if _cf_client is None:
        _cf_client = CloudflareClient()
    return _cf_client
