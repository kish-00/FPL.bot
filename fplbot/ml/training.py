"""Training pipeline for FPL ML models.

Fetches historical data from the FPL API (and Understat for xG/xA),
builds feature matrices, and trains all models.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from loguru import logger

from fplbot.data.cloudflare import get_cloudflare_client
from fplbot.data.fetcher import fetch_players
from fplbot.ml.features import (
    build_player_features,
    get_minutes_feature_columns,
    get_feature_columns,
    get_price_change_feature_columns,
    get_xp_feature_columns,
)
from fplbot.ml.models import MinutesModel, PriceChangeModel, XPModel


def _fetch_historical_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Fetch current FPL data for training.

    Note: The FPL API only provides current-season data, not full history.
    For a production system, you'd want to store weekly snapshots.
    For now, we use current data with ep_next as the target.
    """
    cf_client = get_cloudflare_client()
    bootstrap = cf_client.get_bootstrap()

    if not bootstrap:
        # Fall back to direct API
        players = fetch_players()
        # Convert to DataFrame
        data = []
        for p in players:
            data.append(
                {
                    "id": p.id,
                    "element_type": p.element_type,
                    "team": p.team_id,
                    "now_cost": p.now_cost,
                    "form": p.form,
                    "points_per_game": p.points_per_game,
                    "ict_index": p.ict_index,
                    "ep_next": p.ep_next,
                    "ep_this": p.ep_this,
                    "minutes": p.minutes,
                    "goals_scored": p.goals_scored,
                    "assists": p.assists,
                    "clean_sheets": p.clean_sheets,
                    "goals_conceded": p.goals_conceded,
                    "bonus": p.bonus,
                    "bps": p.bps,
                    "influence": p.influence,
                    "creativity": p.creativity,
                    "threat": p.threat,
                    "selected_by_percent": p.selected_by_percent,
                    "transfers_in_event": p.transfers_in_event,
                    "transfers_out_event": p.transfers_out_event,
                    "transfers_in": p.transfers_in,
                    "transfers_out": p.transfers_out,
                    "chance_of_playing_next_round": p.chance_of_playing_next_round or 100,
                    "cost_change_event": p.cost_change_event,
                    "cost_change_start": p.cost_change_start,
                    "status": p.status,
                    "web_name": p.web_name,
                    "team_name": p.team_name,
                }
            )
        elements_df = pd.DataFrame(data)
    else:
        elements_df = pd.DataFrame(bootstrap["elements"])

    teams_df = pd.DataFrame(bootstrap["teams"])
    fixtures_df = pd.DataFrame(bootstrap.get("fixtures", []))

    return elements_df, teams_df, fixtures_df


def _build_training_data(
    elements_df: pd.DataFrame,
    teams_df: pd.DataFrame,
    fixtures_df: pd.DataFrame,
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray]:
    """Build training feature DataFrame and targets.

    Returns
    -------
    df : pd.DataFrame
        Fully built feature DataFrame (all columns present).
    y_xp : np.ndarray
        Expected points target.
    y_minutes : np.ndarray
        Minutes category target.
    y_price : np.ndarray
        Price change direction target.
    """
    df = build_player_features(elements_df, fixtures_df, teams_df)

    # Target: expected points (use ep_next as proxy for actual points)
    y_xp = df["ep_next"].fillna(0).values.astype(np.float32)

    # Target: minutes category
    # Bin minutes into: 0 (didn't play), 45, 60, 90
    minutes = df["minutes"].fillna(0).values
    y_minutes = np.where(
        minutes == 0, 0, np.where(minutes <= 45, 45, np.where(minutes <= 60, 60, 90))
    )

    # Target: price change direction
    # cost_change_event > 0 means price rose, < 0 means fell
    price_change = df["cost_change_event"].fillna(0).values
    y_price = np.where(price_change > 0, 1, np.where(price_change < 0, -1, 0))

    return df, y_xp, y_minutes, y_price


def _model_feature_matrix(
    df: pd.DataFrame, feature_cols: list[str]
) -> np.ndarray:
    """Build an X matrix for a given feature column list, filling missing cols with 0."""
    for col in feature_cols:
        if col not in df.columns:
            df[col] = 0.0
    return df[feature_cols].fillna(0).values.astype(np.float32)


def train_all_models(
    model_dir: Path | None = None,
    save_format: str = "pkl",
) -> dict[str, dict[str, float]]:
    """Train all ML models and save them.

    Parameters
    ----------
    model_dir : Path, optional
        Directory to save trained models. Defaults to ./models/.
    save_format : str
        Format to save models: "pkl" or "onnx".

    Returns
    -------
    dict[str, dict[str, float]]
        Training metrics for each model.
    """
    if model_dir is None:
        model_dir = Path("models")

    logger.info("Fetching training data from FPL API...")
    elements_df, teams_df, fixtures_df = _fetch_historical_data()

    logger.info("Building training features...")
    df, y_xp, y_minutes, y_price = _build_training_data(elements_df, teams_df, fixtures_df)

    # Per-model feature matrices with leakage-safe column exclusions:
    #   XPModel        -> base features (ep_next/ep_this already excluded)
    #   MinutesModel   -> base features MINUS minutes (target is binned minutes)
    #   PriceChangeModel -> base features (cost_change_* already excluded)
    xp_cols = get_xp_feature_columns()
    minutes_cols = get_minutes_feature_columns()
    price_cols = get_price_change_feature_columns()

    X_xp = _model_feature_matrix(df, xp_cols)
    X_minutes = _model_feature_matrix(df, minutes_cols)
    X_price = _model_feature_matrix(df, price_cols)

    logger.info(
        "Training data: {n} samples | XP: {xp} features | Minutes: {min} features | Price: {price} features",
        n=len(df),
        xp=len(xp_cols),
        min=len(minutes_cols),
        price=len(price_cols),
    )

    metrics: dict[str, dict[str, float]] = {}

    # Train XP model
    logger.info("Training XPModel...")
    xp_model = XPModel(model_dir=model_dir)
    metrics["xp"] = xp_model.train(X_xp, y_xp)
    xp_model.save(format=save_format)

    # Train Minutes model
    logger.info("Training MinutesModel...")
    minutes_model = MinutesModel(model_dir=model_dir)
    metrics["minutes"] = minutes_model.train(X_minutes, y_minutes)
    minutes_model.save(format=save_format)

    # Train Price Change model
    logger.info("Training PriceChangeModel...")
    price_model = PriceChangeModel(model_dir=model_dir)
    metrics["price_change"] = price_model.train(X_price, y_price)
    price_model.save(format=save_format)

    logger.info("All models trained and saved to {model_dir}", model_dir=model_dir)
    return metrics
