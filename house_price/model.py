"""Machine-learning model: training, evaluation, persistence and prediction.

``BasePriceModel`` defines the interface. ``HousePriceModel`` implements it by
training several scikit-learn regressors, comparing them on a held-out test
set and keeping the best one.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from house_price.config import (
    CATEGORICAL_FEATURES,
    FEATURES,
    MODEL_PATH,
    NUMERIC_FEATURES,
    TARGET,
)
from house_price.entities import PropertyFeatures
from house_price.exceptions import HousePriceError, ModelNotTrainedError


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Return R², MAE, RMSE and MAPE for a set of predictions."""
    return {
        "r2": float(r2_score(y_true, y_pred)),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(math.sqrt(mean_squared_error(y_true, y_pred))),
        "mape": float(mean_absolute_percentage_error(y_true, y_pred)),
    }


def build_preprocessor() -> ColumnTransformer:
    """One-hot encode categorical features and scale numeric features."""
    return ColumnTransformer(
        [
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
            ("numeric", StandardScaler(), NUMERIC_FEATURES),
        ]
    )


def candidate_regressors(random_state: int = 42) -> dict[str, Any]:
    """The algorithms compared during training."""
    return {
        "Ridge Regression": Ridge(alpha=1.0),
        "Random Forest": RandomForestRegressor(
            n_estimators=200, min_samples_leaf=2, n_jobs=-1, random_state=random_state
        ),
        "Gradient Boosting": GradientBoostingRegressor(
            n_estimators=400, learning_rate=0.05, max_depth=4, subsample=0.9, random_state=random_state
        ),
    }


def make_pipeline(regressor: Any) -> TransformedTargetRegressor:
    """Wrap a regressor with preprocessing and a log-transformed target.

    House prices are right-skewed, so the model learns ``log(price)`` and
    predictions are converted back with ``exp``.
    """
    pipeline = Pipeline([("preprocess", build_preprocessor()), ("model", regressor)])
    return TransformedTargetRegressor(regressor=pipeline, func=np.log1p, inverse_func=np.expm1)


class BasePriceModel(ABC):
    """Abstract interface every price model must implement."""

    @abstractmethod
    def train(self, df: pd.DataFrame) -> dict[str, Any]:
        """Fit the model on a cleaned DataFrame and return evaluation results."""

    @abstractmethod
    def predict(self, features: PropertyFeatures) -> dict[str, Any]:
        """Predict the price of one property."""

    @property
    @abstractmethod
    def is_trained(self) -> bool:
        """Whether the model is ready to make predictions."""


class HousePriceModel(BasePriceModel):
    """Trains, compares and serves house price regression models."""

    def __init__(self, test_size: float = 0.2, random_state: int = 42) -> None:
        self.test_size = test_size
        self.random_state = random_state
        self._estimator: TransformedTargetRegressor | None = None
        self._info: dict[str, Any] = {}

    # ------------------------------------------------------------------ train
    def train(self, df: pd.DataFrame) -> dict[str, Any]:
        """Train every candidate, keep the best by test R², then refit on all data."""
        if len(df) < 30:
            raise HousePriceError("At least 30 valid rows are needed to train the model")

        X, y = df[FEATURES], df[TARGET].astype(float)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=self.test_size, random_state=self.random_state
        )

        comparison: dict[str, dict[str, float]] = {}
        fitted: dict[str, TransformedTargetRegressor] = {}
        for name, regressor in candidate_regressors(self.random_state).items():
            estimator = make_pipeline(regressor)
            estimator.fit(X_train, y_train)
            comparison[name] = regression_metrics(y_test.to_numpy(), estimator.predict(X_test))
            fitted[name] = estimator

        best_name = max(comparison, key=lambda n: comparison[n]["r2"])
        best = fitted[best_name]

        # Cross-validate the winner for a more robust estimate.
        cv = KFold(n_splits=5, shuffle=True, random_state=self.random_state)
        cv_scores = cross_val_score(make_pipeline(candidate_regressors(self.random_state)[best_name]), X, y, cv=cv, scoring="r2")

        # Prediction interval from test-set errors in log space (≈80% coverage).
        test_pred = best.predict(X_test)
        log_residuals = np.log1p(y_test.to_numpy()) - np.log1p(test_pred)
        interval = (float(np.quantile(log_residuals, 0.10)), float(np.quantile(log_residuals, 0.90)))

        importances = self._feature_importances(best)

        # Refit on the full dataset for production use.
        final = make_pipeline(candidate_regressors(self.random_state)[best_name])
        final.fit(X, y)
        self._estimator = final

        self._info = {
            "model_name": best_name,
            "metrics": comparison[best_name],
            "comparison": comparison,
            "cv_r2_mean": float(cv_scores.mean()),
            "cv_r2_std": float(cv_scores.std()),
            "interval_log": interval,
            "feature_importances": importances,
            "n_samples": int(len(df)),
            "n_train": int(len(X_train)),
            "n_test": int(len(X_test)),
            "trained_at": datetime.now().isoformat(timespec="seconds"),
            "test_actual": y_test.to_numpy().tolist(),
            "test_predicted": test_pred.tolist(),
        }
        return self.info

    @staticmethod
    def _feature_importances(estimator: TransformedTargetRegressor) -> dict[str, float]:
        """Aggregate one-hot importances back to the original feature names."""
        pipeline = estimator.regressor_
        model = pipeline.named_steps["model"]
        names = pipeline.named_steps["preprocess"].get_feature_names_out()
        if hasattr(model, "feature_importances_"):
            raw = np.asarray(model.feature_importances_)
        else:
            raw = np.abs(np.asarray(model.coef_))
        totals: dict[str, float] = {f: 0.0 for f in FEATURES}
        for name, value in zip(names, raw):
            column = name.split("__", 1)[1]
            original = next((f for f in CATEGORICAL_FEATURES if column.startswith(f + "_")), column)
            totals[original] += float(value)
        total = sum(totals.values()) or 1.0
        return dict(sorted(((k, v / total) for k, v in totals.items()), key=lambda kv: -kv[1]))

    # ---------------------------------------------------------------- predict
    @property
    def is_trained(self) -> bool:
        return self._estimator is not None

    @property
    def info(self) -> dict[str, Any]:
        """Training details: chosen model, metrics, comparison and importances."""
        return dict(self._info)

    def predict(self, features: PropertyFeatures) -> dict[str, Any]:
        """Predict a price with an ~80% likely range."""
        return self.predict_many([features])[0]

    def predict_many(self, items: list[PropertyFeatures]) -> list[dict[str, Any]]:
        if not self.is_trained:
            raise ModelNotTrainedError("The model has not been trained yet")
        frame = pd.DataFrame([f.to_dict() for f in items], columns=FEATURES)
        prices = self._estimator.predict(frame)
        low_adj, high_adj = self._info.get("interval_log", (0.0, 0.0))
        results = []
        for price in prices:
            price = max(float(price), 0.0)
            results.append(
                {
                    "predicted_price": round(price, -3),
                    "lower_bound": round(math.expm1(math.log1p(price) + low_adj), -3),
                    "upper_bound": round(math.expm1(math.log1p(price) + high_adj), -3),
                    "model_name": self._info.get("model_name", "unknown"),
                }
            )
        return results

    # ------------------------------------------------------------ persistence
    def save(self, path: str | Path = MODEL_PATH) -> Path:
        if not self.is_trained:
            raise ModelNotTrainedError("Cannot save an untrained model")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"estimator": self._estimator, "info": self._info}, path)
        return path

    @classmethod
    def load(cls, path: str | Path = MODEL_PATH) -> "HousePriceModel":
        path = Path(path)
        if not path.exists():
            raise ModelNotTrainedError(f"No saved model at {path}")
        try:
            bundle = joblib.load(path)
            model = cls()
            model._estimator = bundle["estimator"]
            model._info = bundle["info"]
        except (KeyError, EOFError, ValueError, AttributeError, ImportError) as exc:
            raise HousePriceError(f"Saved model is corrupt or incompatible: {exc}") from exc
        return model
