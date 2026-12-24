"""Tests for the disk cache layer (offline, no network).

Covers: fetch -> save -> reload returns identical JSON, TTL expiry, offline
mode returning stale data, and atomic writes.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from fplbot.data.cache import CacheManager


def _write_stale(cache: CacheManager, endpoint: str, data: object, age_seconds: float) -> None:
    """Write a cache entry with an mtime `age_seconds` in the past."""
    cache.put(endpoint, data)
    path = cache.cache_path(endpoint)
    past = time.time() - age_seconds
    os_times = (past, past)
    os.utime(path, os_times)


def test_cache_round_trip_returns_identical_json(tmp_path: Path) -> None:
    cache = CacheManager(cache_dir=tmp_path)
    payload = {"elements": [{"id": 1, "web_name": "Saka", "now_cost": 80}], "teams": []}

    assert cache.get("bootstrap-static/") is None  # empty on first read
    cache.put("bootstrap-static/", payload)
    reloaded = cache.get("bootstrap-static/")

    assert reloaded == payload, "round-trip must return identical JSON"


def test_cache_expires_after_ttl(tmp_path: Path) -> None:
    cache = CacheManager(cache_dir=tmp_path)
    payload = {"id": 1}

    # Write fresh, then artificially age beyond TTL (default TTL = 1 hour).
    _write_stale(cache, "element-summary/1/", payload, age_seconds=2 * 3600)

    assert cache.get("element-summary/1/") is None, "expired entry must not be returned fresh"


def test_offline_returns_stale_data(tmp_path: Path) -> None:
    cache = CacheManager(cache_dir=tmp_path)
    payload = {"id": 1}

    _write_stale(cache, "fixtures/", payload, age_seconds=10 * 3600)

    # Fresh read returns None (expired), offline read returns the stale value.
    assert cache.get("fixtures/") is None
    assert cache.get_offline("fixtures/") == payload, "offline mode must return last cached value"


def test_unknown_endpoint_uses_default_ttl(tmp_path: Path) -> None:
    cache = CacheManager(cache_dir=tmp_path)
    payload = {"ok": True}

    _write_stale(cache, "some-weird-endpoint/", payload, age_seconds=2 * 3600)

    # Default TTL is 1 hour; 2 hours old should be expired for fresh reads.
    assert cache.get("some-weird-endpoint/") is None


def test_has_and_age(tmp_path: Path) -> None:
    cache = CacheManager(cache_dir=tmp_path)
    assert cache.has("bootstrap-static/") is False
    assert cache.age("bootstrap-static/") is None

    cache.put("bootstrap-static/", {"a": 1})
    assert cache.has("bootstrap-static/") is True
    assert cache.age("bootstrap-static/") >= 0

    cache.clear("bootstrap-static/")
    assert cache.has("bootstrap-static/") is False


def test_atomic_write_no_tmp_leftover(tmp_path: Path) -> None:
    cache = CacheManager(cache_dir=tmp_path)
    cache.put("bootstrap-static/", {"x": 1})
    tmp_files = list(tmp_path.glob("*.tmp"))
    assert tmp_files == [], "no .tmp files should remain after an atomic write"


def test_clear_all(tmp_path: Path) -> None:
    cache = CacheManager(cache_dir=tmp_path)
    cache.put("bootstrap-static/", {"a": 1})
    cache.put("fixtures/", [{"id": 1}])

    cache.clear()
    assert cache.has("bootstrap-static/") is False
    assert cache.has("fixtures/") is False
    assert list(tmp_path.glob("*.json")) == []
