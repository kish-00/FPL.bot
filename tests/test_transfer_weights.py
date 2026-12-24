"""Tests for the transfer scoring weights config (Day 9).

Verifies the YAML loads and that sell/buy weights are normalized to 1.0.
"""

from __future__ import annotations

from pathlib import Path

import yaml


def test_transfer_weights_load_and_normalize() -> None:
    path = Path("fplbot/config/transfer_weights.yaml")
    assert path.exists(), "transfer_weights.yaml must exist"

    with path.open() as f:
        weights = yaml.safe_load(f)

    sell = weights["sell"]
    buy = weights["buy"]

    assert abs(sum(sell.values()) - 1.0) < 1e-9, f"sell weights sum to {sum(sell.values())}"
    assert abs(sum(buy.values()) - 1.0) < 1e-9, f"buy weights sum to {sum(buy.values())}"

    # Expected feature keys present.
    assert set(sell) >= {"form", "fixtures", "availability", "minutes"}
    assert set(buy) >= {"form", "fixtures", "minutes", "value", "ml_blend"}

    # Hit economics present.
    assert "gain_threshold" in weights["hit"]
    assert "lookahead_gws" in weights["hit"]
