"""ML inference — load trained models and make predictions.

Supports both pickle (local) and ONNX (Workers AI / local inference) formats.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from loguru import logger

from fplbot.ml.features import (
    build_player_features,
    get_minutes_feature_columns,
    get_feature_columns,
    get_price_change_feature_columns,
    get_xp_feature_columns,
)
from fplbot.ml.models import MinutesModel, PriceChangeModel, XPModel


class ModelManager:
    """Manages loading and running all FPL ML models."""

    def __init__(self, model_dir: Path | None = None, use_onnx: bool = False):
        self.model_dir = model_dir or Path("models")
        self.use_onnx = use_onnx
        self.xp_model: XPModel | None = None
        self.minutes_model: MinutesModel | None = None
        self.price_model: PriceChangeModel | None = None
        self._loaded = False

    def load(self) -> None:
        """Load all trained models."""
        format = "onnx" if self.use_onnx else "pkl"

        self.xp_model = XPModel(model_dir=self.model_dir)
        self.xp_model.load(format=format)

        self.minutes_model = MinutesModel(model_dir=self.model_dir)
        self.minutes_model.load(format=format)

        self.price_model = PriceChangeModel(model_dir=self.model_dir)
        self.price_model.load(format=format)

        self._loaded = True
        logger.info(
            "All ML models loaded from {dir} (format={fmt})", dir=self.model_dir, fmt=format
        )

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    def _extract_features(
        self,
        players_df: pd.DataFrame,
        feature_cols: list[str],
        fixtures_df: pd.DataFrame | None = None,
        teams_df: pd.DataFrame | None = None,
    ) -> np.ndarray:
        """Extract feature matrix from player DataFrame using the given columns."""
        df = build_player_features(players_df, fixtures_df, teams_df)
        # Ensure all expected feature columns are present (fill missing with 0)
        for col in feature_cols:
            if col not in df.columns:
                df[col] = 0.0
        X = df[feature_cols].fillna(0).values.astype(np.float32)
        return np.asarray(X)

    def predict_xp(
        self,
        players_df: pd.DataFrame,
        fixtures_df: pd.DataFrame | None = None,
        teams_df: pd.DataFrame | None = None,
    ) -> np.ndarray:
        """Predict expected points for each player."""
        self._ensure_loaded()
        assert self.xp_model is not None
        X = self._extract_features(players_df, get_xp_feature_columns(), fixtures_df, teams_df)
        if self.use_onnx:
            return self.xp_model.predict_onnx(X).flatten()
        return self.xp_model.predict(X).flatten()

    def predict_minutes(
        self,
        players_df: pd.DataFrame,
        fixtures_df: pd.DataFrame | None = None,
        teams_df: pd.DataFrame | None = None,
    ) -> np.ndarray:
        """Predict minutes category for each player."""
        self._ensure_loaded()
        assert self.minutes_model is not None
        X = self._extract_features(
            players_df, get_minutes_feature_columns(), fixtures_df, teams_df
        )
        if self.use_onnx:
            return self.minutes_model.predict_onnx(X).flatten()
        return self.minutes_model.predict(X).flatten()

    def predict_price_change(
        self,
        players_df: pd.DataFrame,
        fixtures_df: pd.DataFrame | None = None,
        teams_df: pd.DataFrame | None = None,
    ) -> np.ndarray:
        """Predict price change direction (-1=fall, 0=same, 1=rise)."""
        self._ensure_loaded()
        assert self.price_model is not None
        X = self._extract_features(players_df, get_price_change_feature_columns(), fixtures_df, teams_df)
        if self.use_onnx:
            return self.price_model.predict_onnx(X).flatten()
        return self.price_model.predict(X).flatten()

    def predict_all(
        self,
        players_df: pd.DataFrame,
        fixtures_df: pd.DataFrame | None = None,
        teams_df: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        """Run all predictions and return a DataFrame with results."""
        self._ensure_loaded()

        xp = self.predict_xp(players_df, fixtures_df, teams_df)
        minutes = self.predict_minutes(players_df, fixtures_df, teams_df)
        price = self.predict_price_change(players_df, fixtures_df, teams_df)

        result = players_df.copy()
        result["ml_xp"] = xp
        result["ml_minutes"] = minutes
        result["ml_price_change"] = price

        return result


_model_manager: ModelManager | None = None


def get_model_manager(model_dir: Path | None = None, use_onnx: bool = False) -> ModelManager:
    """Get or create a singleton ModelManager."""
    global _model_manager
    if _model_manager is None:
        _model_manager = ModelManager(model_dir=model_dir, use_onnx=use_onnx)
    return _model_manager
