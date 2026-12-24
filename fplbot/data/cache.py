"""Disk cache for FPL API responses.

Provides a small, independently-testable cache layer: fetch -> disk -> reload,
with a time-to-live per endpoint type and an offline mode that returns the last
cached value even after expiry. This is the backbone of the offline test suite
(Chapter 16): tests never touch the network, they run against frozen snapshots.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


class CacheManager:
    """JSON disk cache with per-endpoint TTL and offline fallback.

    Files are written atomically (temp file + os.replace) so a crash never
    leaves a half-written cache. Keys are derived from the endpoint string so
    the same endpoint always maps to the same file.
    """

    # Default TTL (seconds) per endpoint type. Override via constructor.
    DEFAULT_TTLS: dict[str, int] = {
        "bootstrap-static": 6 * 3600,        # 6 hours
        "fixtures": 6 * 3600,                # 6 hours
        "event-live": 60,                    # 1 minute while matches are live
        "event-status": 15 * 60,             # 15 minutes
        "element-summary": 60 * 60,          # 1 hour
        "entry": 6 * 3600,                   # 6 hours
        "entry-history": 6 * 3600,           # 6 hours
        "entry-picks": 6 * 3600,             # 6 hours
        "entry-transfers": 6 * 3600,         # 6 hours
        "my-team": 15 * 60,                  # 15 minutes (authenticated)
        "default": 3600,                     # 1 hour fallback
    }

    def __init__(
        self,
        cache_dir: str | Path = "data/cache",
        ttls: dict[str, int] | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttls = dict(self.DEFAULT_TTLS)
        if ttls:
            self.ttls.update(ttls)

    # ── key / path ──────────────────────────────────────────────────────

    def _safe_key(self, endpoint: str) -> str:
        """Derive a filesystem-safe filename from an endpoint."""
        safe = endpoint.strip("/").replace("/", "_").replace("{", "_").replace("}", "_")
        return f"{safe}.json"

    def _ttl_for(self, endpoint: str) -> int:
        """Pick the TTL for an endpoint by matching known prefixes."""
        for prefix, ttl in self.ttls.items():
            if prefix == "default":
                continue
            if endpoint.startswith(prefix):
                return ttl
        return self.ttls["default"]

    def cache_path(self, endpoint: str) -> Path:
        return self.cache_dir / self._safe_key(endpoint)

    # ── read / write ────────────────────────────────────────────────────

    def get(self, endpoint: str) -> Any | None:
        """Return parsed JSON if a fresh (within-TTL) cache entry exists."""
        path = self.cache_path(endpoint)
        if not path.exists():
            return None
        age = time.time() - path.stat().st_mtime
        if age > self._ttl_for(endpoint):
            return None
        try:
            return json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return None

    def put(self, endpoint: str, data: Any) -> None:
        """Persist parsed JSON to disk atomically."""
        path = self.cache_path(endpoint)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        os.replace(tmp, path)

    def get_offline(self, endpoint: str) -> Any | None:
        """Return the last cached value regardless of age (offline mode).

        Used when the network is unavailable; never refetches.
        """
        path = self.cache_path(endpoint)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return None

    def has(self, endpoint: str) -> bool:
        return self.cache_path(endpoint).exists()

    def age(self, endpoint: str) -> float | None:
        """Seconds since the cache file was written, or None if absent."""
        path = self.cache_path(endpoint)
        if not path.exists():
            return None
        return time.time() - path.stat().st_mtime

    def clear(self, endpoint: str | None = None) -> None:
        """Remove one cache entry, or the whole cache if endpoint is None."""
        if endpoint is None:
            for p in self.cache_dir.glob("*.json"):
                p.unlink()
        else:
            self.cache_path(endpoint).unlink(missing_ok=True)  # type: ignore[arg-type]
