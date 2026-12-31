"""Tests for the ML feature engineering, training, and inference pipeline."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from fplbot.ml.features import (
    build_player_features,
    get_feature_columns,
    get_minutes_feature_columns,
    get_price_change_feature_columns,
    get_xp_feature_columns,
)
from fplbot.ml.models import MinutesModel, PriceChangeModel, XPModel


def _make_elements_df(n: int = 60) -> pd.DataFrame:
    """Generate a synthetic FPL elements DataFrame."""
    rng = np.random.default_rng(42)
    rows = []
    for i in range(1, n + 1):
        etype = (i % 4) + 1
        rows.append(
            {
                "id": i,
                "web_name": f"P{i}",
                "first_name": "F",
                "second_name": f"P{i}",
                "element_type": etype,
                "team": (i % 10) + 1,
                "now_cost": int(rng.integers(40, 140)),
                "form": float(rng.uniform(0, 10)),
                "points_per_game": float(rng.uniform(0, 8)),
                "ict_index": float(rng.uniform(0, 20)),
                "ep_next": float(rng.uniform(0, 10)),
                "ep_this": float(rng.uniform(0, 10)),
                "minutes": int(rng.integers(0, 3000)),
                "goals_scored": int(rng.integers(0, 20)),
                "assists": int(rng.integers(0, 15)),
                "clean_sheets": int(rng.integers(0, 15)),
                "goals_conceded": int(rng.integers(0, 50)),
                "bonus": int(rng.integers(0, 30)),
                "bps": int(rng.integers(0, 500)),
                "influence": float(rng.uniform(0, 800)),
                "creativity": float(rng.uniform(0, 400)),
                "threat": float(rng.uniform(0, 400)),
                "selected_by_percent": float(rng.uniform(0, 60)),
                "transfers_in_event": int(rng.integers(0, 100000)),
                "transfers_out_event": int(rng.integers(0, 100000)),
                "transfers_in": int(rng.integers(0, 1000000)),
                "transfers_out": int(rng.integers(0, 1000000)),
                "chance_of_playing_next_round": 100,
                "cost_change_event": int(rng.integers(-2, 3)),
                "cost_change_start": int(rng.integers(-10, 10)),
                "status": "a",
                "news": "",
                "news_dt": None,
            }
        )
    return pd.DataFrame(rows)


def _make_teams_df() -> pd.DataFrame:
    return pd.DataFrame(
        {"id": range(1, 11), "name": [f"Team{i}" for i in range(1, 11)], "strength": [3] * 10}
    )


def test_build_features_has_expected_columns() -> None:
    elements = _make_elements_df()
    teams = _make_teams_df()

    df = build_player_features(elements, None, teams)

    for col in get_feature_columns():
        assert col in df.columns, f"missing feature column: {col}"
    assert len(df) == len(elements)


def test_build_features_handles_missing_optional_data() -> None:
    elements = _make_elements_df()
    # No fixtures, no teams
    df = build_player_features(elements)
    assert "fixture_difficulty" in df.columns
    assert df["fixture_difficulty"].notna().all()


def _training_matrices() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    elements = _make_elements_df(120)
    teams = _make_teams_df()
    df = build_player_features(elements, None, teams)

    feature_cols = get_feature_columns()
    for col in feature_cols:
        if col not in df.columns:
            df[col] = 0.0
    X = df[feature_cols].fillna(0).values.astype(np.float32)

    y_xp = df["ep_next"].fillna(0).values.astype(np.float32)
    minutes = df["minutes"].fillna(0).values
    y_minutes = np.where(
        minutes == 0, 0, np.where(minutes <= 45, 45, np.where(minutes <= 60, 60, 90))
    )
    price_change = df["cost_change_event"].fillna(0).values
    y_price = np.where(price_change > 0, 1, np.where(price_change < 0, -1, 0))
    return X, y_xp, y_minutes, y_price


def test_xp_model_train_and_predict(tmp_path: Path) -> None:
    X, y_xp, _, _ = _training_matrices()

    model = XPModel(model_dir=tmp_path)
    metrics = model.train(X, y_xp)

    assert metrics["mae"] >= 0
    assert metrics["n_train"] > 0
    preds = model.predict(X[:5])
    assert len(preds) == 5

    # Save and reload
    model.save()
    model2 = XPModel(model_dir=tmp_path)
    model2.load()
    preds2 = model2.predict(X[:5])
    np.testing.assert_allclose(preds, preds2)


def test_minutes_model_train_and_predict(tmp_path: Path) -> None:
    X, _, y_minutes, _ = _training_matrices()

    # Ensure at least 2 classes per split for stratify
    model = MinutesModel(model_dir=tmp_path)
    metrics = model.train(X, y_minutes)

    assert 0 <= metrics["accuracy"] <= 1
    preds = model.predict(X[:5])
    assert len(preds) == 5
    proba = model.predict_proba(X[:5])
    assert proba.shape[0] == 5


def test_price_change_model_train_and_predict(tmp_path: Path) -> None:
    X, _, _, y_price = _training_matrices()

    model = PriceChangeModel(model_dir=tmp_path)
    metrics = model.train(X, y_price)

    assert 0 <= metrics["accuracy"] <= 1
    preds = model.predict(X[:5])
    assert len(preds) == 5
    assert set(np.unique(preds)).issubset({-1, 0, 1})


# ── Leakage regression tests ──────────────────────────────────────────


def test_value_ep_not_computed() -> None:
    """value_ep (ep_next / price) is dead weight and must not be computed."""
    elements = _make_elements_df()
    teams = _make_teams_df()
    df = build_player_features(elements, None, teams)
    assert "value_ep" not in df.columns, "value_ep must not be a computed column"


def test_minutes_excluded_from_minutes_model_features() -> None:
    """MinutesModel must not see `minutes` (its target is binned minutes)."""
    cols = get_minutes_feature_columns()
    assert "minutes" not in cols, "minutes must be excluded from MinutesModel features"


def test_minutes_included_in_xp_features() -> None:
    """XPModel may legitimately use `minutes` as a leading indicator."""
    cols = get_xp_feature_columns()
    assert "minutes" in cols, "minutes should be available to XPModel"


def test_per_model_feature_sets_differ() -> None:
    """Each model gets its own feature set; minutes exclusion is MinutesModel-specific."""
    xp_cols = set(get_xp_feature_columns())
    min_cols = set(get_minutes_feature_columns())
    price_cols = set(get_price_change_feature_columns())
    assert "minutes" in xp_cols
    assert "minutes" not in min_cols
    assert "minutes" in price_cols
    # All three sets share the same non-leaking base minus the per-model exclusion.
    assert min_cols == xp_cols - {"minutes"}
    assert price_cols == xp_cols


def test_no_leaking_features_in_any_model_set() -> None:
    """ep_next, ep_this, value_ep, cost_change_event, cost_change_start
    must not appear in any per-model feature set."""
    leaking = {"ep_next", "ep_this", "value_ep", "cost_change_event", "cost_change_start"}
    for cols in (
        get_xp_feature_columns(),
        get_minutes_feature_columns(),
        get_price_change_feature_columns(),
    ):
        leaking_found = leaking.intersection(cols)
        assert not leaking_found, f"leaking feature(s) present: {leaking_found}"


def test_per_model_feature_columns_metadata() -> None:
    """Each model exposes feature_columns matching its getter.

    XPModel and PriceChangeModel: 29 columns equal to get_xp_feature_columns()
    / get_price_change_feature_columns(). MinutesModel: 28 columns equal to
    get_minutes_feature_columns() (the base set minus "minutes").
    """
    xp = XPModel()
    minutes = MinutesModel()
    price = PriceChangeModel()

    assert list(xp.feature_columns) == get_xp_feature_columns()
    assert len(xp.feature_columns) == 29
    assert list(minutes.feature_columns) == get_minutes_feature_columns()
    assert len(minutes.feature_columns) == 28
    assert "minutes" not in minutes.feature_columns
    assert list(price.feature_columns) == get_price_change_feature_columns()
    assert len(price.feature_columns) == 29
    # XP and PriceChange share the same feature set.
    assert list(xp.feature_columns) == list(price.feature_columns)
