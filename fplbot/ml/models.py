"""ML models for FPL prediction.

Uses scikit-learn for training and ONNX for export/inference.
Models:
  - XPModel: predicts expected points for a player in the next gameweek
  - MinutesModel: predicts minutes played (0, 45, 60, 90)
  - PriceChangeModel: predicts price change direction (rise/fall/same)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
from loguru import logger
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.metrics import accuracy_score, mean_absolute_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from fplbot.ml.features import (
    get_minutes_feature_columns,
    get_price_change_feature_columns,
    get_xp_feature_columns,
)


class BaseFPLModel:
    """Base class for FPL ML models."""

    def __init__(self, model_dir: Path | None = None, model_name: str = "model"):
        self.model_dir = model_dir or Path("models")
        self.model_name = model_name
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.pipeline: Pipeline | None = None
        self.is_trained = False
        self.feature_columns: list[str] | None = None
        self.metrics: dict[str, float] = {}

    def _model_path(self, extension: str = "pkl") -> Path:
        return self.model_dir / f"{self.model_name}.{extension}"

    def save(self, format: str = "pkl") -> Path:
        """Save the trained model."""
        if self.pipeline is None:
            raise ValueError("No model to save — train first.")
        if format == "pkl":
            path = self._model_path("pkl")
            joblib.dump(self.pipeline, path)
        elif format == "onnx":
            path = self._model_path("onnx")
            self._export_onnx(path)
        else:
            raise ValueError(f"Unknown format: {format}")
        logger.info("Saved model to {path}", path=path)
        return path

    def load(self, format: str = "pkl") -> None:
        """Load a trained model."""
        if format == "pkl":
            path = self._model_path("pkl")
            self.pipeline = joblib.load(path)
        elif format == "onnx":
            path = self._model_path("onnx")
            self.pipeline = self._load_onnx(path)
        else:
            raise ValueError(f"Unknown format: {format}")
        self.is_trained = True
        logger.info("Loaded model from {path}", path=path)

    def _export_onnx(self, path: Path) -> None:
        """Export the model to ONNX format."""
        try:
            from skl2onnx import convert_sklearn
            from skl2onnx.common.data_types import FloatTensorType

            initial_type = [("float_input", FloatTensorType([None, len(self.feature_columns)]))]
            onnx_model = convert_sklearn(self.pipeline, initial_types=initial_type, target_opset=12)
            path.write_bytes(onnx_model.SerializeToString())
        except ImportError:
            logger.warning("skl2onnx not installed — saving as pickle instead")
            self.save(format="pkl")

    def _load_onnx(self, path: Path) -> Any:
        """Load an ONNX model for inference."""
        try:
            import onnxruntime as ort

            return ort.InferenceSession(str(path))
        except ImportError:
            logger.warning("onnxruntime not installed — cannot load ONNX")
            return None

    def predict_onnx(self, X: np.ndarray) -> np.ndarray:
        """Predict using ONNX runtime (if available)."""
        onnx_path = self._model_path("onnx")
        if not onnx_path.exists():
            raise FileNotFoundError(f"ONNX model not found: {onnx_path}")
        try:
            import onnxruntime as ort

            session = ort.InferenceSession(str(onnx_path))
            input_name = session.get_inputs()[0].name
            result = session.run(None, {input_name: X.astype(np.float32)})
            return np.asarray(result[0])
        except ImportError:
            raise ImportError("onnxruntime not installed") from None


class XPModel(BaseFPLModel):
    """Predicts expected points for a player in the next gameweek.

    Uses GradientBoostingRegressor with FPL features.
    Target: ep_next (FPL's expected points) or actual points from history.
    """

    def __init__(self, model_dir: Path | None = None):
        super().__init__(model_dir=model_dir, model_name="xp_model")
        self.feature_columns = list(get_xp_feature_columns())

    def build_pipeline(self) -> Pipeline:
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "regressor",
                    GradientBoostingRegressor(
                        n_estimators=100,
                        learning_rate=0.1,
                        max_depth=5,
                        random_state=42,
                    ),
                ),
            ]
        )

    def train(self, X: np.ndarray, y: np.ndarray) -> dict[str, float]:
        """Train the model and return metrics."""
        self.pipeline = self.build_pipeline()

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        self.pipeline.fit(X_train, y_train)
        self.is_trained = True

        y_pred = self.pipeline.predict(X_test)
        self.metrics = {
            "mae": float(mean_absolute_error(y_test, y_pred)),
            "rmse": float(np.sqrt(np.mean((y_test - y_pred) ** 2))),
            "n_train": len(X_train),
            "n_test": len(X_test),
        }
        logger.info("XPModel trained: {metrics}", metrics=self.metrics)
        return self.metrics

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict expected points."""
        if self.pipeline is None:
            raise ValueError("Model not trained or loaded.")
        return np.asarray(self.pipeline.predict(X))


class MinutesModel(BaseFPLModel):
    """Predicts minutes played category (0, 45, 60, 90) for a player.

    Uses GradientBoostingClassifier.
    """

    def __init__(self, model_dir: Path | None = None):
        super().__init__(model_dir=model_dir, model_name="minutes_model")
        self.classes_ = np.array([0, 45, 60, 90])
        self.feature_columns = list(get_minutes_feature_columns())

    def build_pipeline(self) -> Pipeline:
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "classifier",
                    GradientBoostingClassifier(
                        n_estimators=100,
                        learning_rate=0.1,
                        max_depth=5,
                        random_state=42,
                    ),
                ),
            ]
        )

    def train(self, X: np.ndarray, y: np.ndarray) -> dict[str, float]:
        """Train the model and return metrics."""
        self.pipeline = self.build_pipeline()

        # Stratify only if every class has at least 2 members.
        _, class_counts = np.unique(y, return_counts=True)
        stratify = y if int(np.min(class_counts)) >= 2 else None

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=stratify
        )

        self.pipeline.fit(X_train, y_train)
        self.is_trained = True

        y_pred = self.pipeline.predict(X_test)
        self.metrics = {
            "accuracy": float(accuracy_score(y_test, y_pred)),
            "n_train": len(X_train),
            "n_test": len(X_test),
        }
        logger.info("MinutesModel trained: {metrics}", metrics=self.metrics)
        return self.metrics

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict minutes category."""
        if self.pipeline is None:
            raise ValueError("Model not trained or loaded.")
        return np.asarray(self.pipeline.predict(X))

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Predict probabilities for each minutes category."""
        if self.pipeline is None:
            raise ValueError("Model not trained or loaded.")
        return np.asarray(self.pipeline.predict_proba(X))


class PriceChangeModel(BaseFPLModel):
    """Predicts price change direction: -1 (fall), 0 (same), 1 (rise).

    Uses GradientBoostingClassifier.
    """

    def __init__(self, model_dir: Path | None = None):
        super().__init__(model_dir=model_dir, model_name="price_change_model")
        self.classes_ = np.array([-1, 0, 1])
        self.feature_columns = list(get_price_change_feature_columns())

    def build_pipeline(self) -> Pipeline:
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "classifier",
                    GradientBoostingClassifier(
                        n_estimators=100,
                        learning_rate=0.1,
                        max_depth=5,
                        random_state=42,
                    ),
                ),
            ]
        )

    def train(self, X: np.ndarray, y: np.ndarray) -> dict[str, float]:
        """Train the model and return metrics."""
        self.pipeline = self.build_pipeline()

        # Stratify only if every class has at least 2 members.
        _, class_counts = np.unique(y, return_counts=True)
        stratify = y if int(np.min(class_counts)) >= 2 else None

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=stratify
        )

        self.pipeline.fit(X_train, y_train)
        self.is_trained = True

        y_pred = self.pipeline.predict(X_test)
        self.metrics = {
            "accuracy": float(accuracy_score(y_test, y_pred)),
            "n_train": len(X_train),
            "n_test": len(X_test),
        }
        logger.info("PriceChangeModel trained: {metrics}", metrics=self.metrics)
        return self.metrics

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict price change direction (-1, 0, 1)."""
        if self.pipeline is None:
            raise ValueError("Model not trained or loaded.")
        return np.asarray(self.pipeline.predict(X))

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Predict probabilities for each price change class."""
        if self.pipeline is None:
            raise ValueError("Model not trained or loaded.")
        return np.asarray(self.pipeline.predict_proba(X))
