from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from .schemas import FEATURE_NAMES, HousingFeatures

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "housing.csv"
ARTIFACT_DIR = BASE_DIR / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "model.joblib"
METRICS_PATH = ARTIFACT_DIR / "metrics.json"


class LinearRegressionModel:
    """Ordinary least-squares regression implemented with NumPy only.

    Windows Application Control on some machines blocks scikit-learn/scipy DLLs;
    this keeps the same API surface (intercept_, coef_, predict) without those deps.
    """

    def __init__(self) -> None:
        self.intercept_: float = 0.0
        self.coef_: np.ndarray = np.zeros(0)

    def fit(self, X: np.ndarray, y: np.ndarray) -> LinearRegressionModel:
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        design = np.column_stack([np.ones(len(X)), X])
        beta, _, _, _ = np.linalg.lstsq(design, y, rcond=None)
        self.intercept_ = float(beta[0])
        self.coef_ = beta[1:].astype(float)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=float)
        return self.intercept_ + X @ self.coef_


def _load_csv(path: Path) -> tuple[np.ndarray, np.ndarray]:
    rows: list[list[float]] = []
    prices: list[float] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for record in reader:
            rows.append([float(record[name]) for name in FEATURE_NAMES])
            prices.append(float(record["price"]))
    return np.asarray(rows, dtype=float), np.asarray(prices, dtype=float)


def _train_test_split(
    X: np.ndarray, y: np.ndarray, test_size: float = 0.2, random_state: int = 42
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(random_state)
    indices = rng.permutation(len(X))
    test_count = max(1, int(round(len(X) * test_size)))
    test_idx = indices[:test_count]
    train_idx = indices[test_count:]
    return X[train_idx], X[test_idx], y[train_idx], y[test_idx]


def _r2_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    if ss_tot == 0:
        return 0.0
    return 1.0 - ss_res / ss_tot


class HousingPriceModel:
    def __init__(self) -> None:
        self.model: LinearRegressionModel | None = None
        self.metrics: dict[str, Any] = {}
        self.training_samples: int = 0

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    def train(self, data_path: Path | None = None) -> dict[str, Any]:
        path = data_path or DATA_PATH
        X, y = _load_csv(path)
        self.training_samples = len(X)

        X_train, X_test, y_train, y_test = _train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model = LinearRegressionModel()
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        self.metrics = {
            "r2_score": float(_r2_score(y_test, y_pred)),
            "mae": float(np.mean(np.abs(y_test - y_pred))),
            "rmse": float(np.sqrt(np.mean((y_test - y_pred) ** 2))),
            "train_size": int(len(X_train)),
            "test_size": int(len(X_test)),
        }
        self.model = model
        return self.metrics

    def save(self) -> None:
        if self.model is None:
            raise RuntimeError("Model has not been trained.")
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "model": self.model,
                "metrics": self.metrics,
                "training_samples": self.training_samples,
                "feature_names": FEATURE_NAMES,
            },
            MODEL_PATH,
        )
        METRICS_PATH.write_text(json.dumps(self.metrics, indent=2))

    def load(self) -> None:
        if not MODEL_PATH.exists():
            self.train()
            self.save()
            return
        try:
            artifact = joblib.load(MODEL_PATH)
            model = artifact["model"]
            # Re-train if an older sklearn artifact can't be used under App Control.
            if not isinstance(model, LinearRegressionModel):
                self.train()
                self.save()
                return
            self.model = model
            self.metrics = artifact.get("metrics", {})
            self.training_samples = artifact.get("training_samples", 0)
        except Exception:
            self.train()
            self.save()

    def predict(self, features: list[HousingFeatures]) -> list[float]:
        if self.model is None:
            raise RuntimeError("Model is not loaded.")
        rows = [[getattr(item, name) for name in FEATURE_NAMES] for item in features]
        preds = self.model.predict(np.array(rows, dtype=float))
        return [float(round(p, 2)) for p in preds]

    def get_info(self) -> dict[str, Any]:
        if self.model is None:
            raise RuntimeError("Model is not loaded.")
        return {
            "model_type": type(self.model).__name__,
            "feature_names": FEATURE_NAMES,
            "intercept": float(self.model.intercept_),
            "coefficients": [
                {"feature": name, "coefficient": float(coef)}
                for name, coef in zip(FEATURE_NAMES, self.model.coef_)
            ],
            "metrics": self.metrics,
            "training_samples": self.training_samples,
        }


housing_model = HousingPriceModel()
