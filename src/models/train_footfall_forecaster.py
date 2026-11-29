"""
Hourly Footfall Time-Series Forecaster for GeoPulse.

Aggregates mobility telemetry into hourly footfall counts, engineers cyclical
temporal encodings (sin/cos hour, day of week) and autoregressive lag/rolling
features, and trains regression models with chronological train/test splitting
to prevent temporal data leakage.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.config import ROOT_DIR

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

FORECAST_FEATURES: List[str] = [
    "hour",
    "day_of_week",
    "is_weekend",
    "sin_hour",
    "cos_hour",
    "lag_1h",
    "lag_24h",
    "rolling_mean_6h",
    "rolling_mean_24h",
]


def build_hourly_timeseries(df_telemetry: pd.DataFrame) -> pd.DataFrame:
    """Aggregate ping-level telemetry into a continuous hourly time series
    with cyclical, lag, and rolling window features.
    """
    df = df_telemetry.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["timestamp_hour"] = df["timestamp"].dt.floor("h")

    # Create full continuous hourly index so zero-traffic hours are preserved
    min_h = df["timestamp_hour"].min()
    max_h = df["timestamp_hour"].max()
    full_idx = pd.date_range(start=min_h, end=max_h, freq="h")

    hourly = (
        df.groupby("timestamp_hour")
        .size()
        .reindex(full_idx, fill_value=0)
        .rename_axis("timestamp_hour")
        .reset_index(name="footfall_count")
    )

    hourly["hour"] = hourly["timestamp_hour"].dt.hour
    hourly["day_of_week"] = hourly["timestamp_hour"].dt.dayofweek
    hourly["is_weekend"] = (hourly["day_of_week"] >= 5).astype(int)

    # Cyclical hour encodings (24-hour periodicity)
    hourly["sin_hour"] = np.sin(2 * np.pi * hourly["hour"] / 24.0)
    hourly["cos_hour"] = np.cos(2 * np.pi * hourly["hour"] / 24.0)

    # Autoregressive lags & shifted rolling averages (no future leakage)
    hourly["lag_1h"] = hourly["footfall_count"].shift(1)
    hourly["lag_24h"] = hourly["footfall_count"].shift(24)
    hourly["rolling_mean_6h"] = hourly["footfall_count"].shift(1).rolling(6, min_periods=1).mean()
    hourly["rolling_mean_24h"] = hourly["footfall_count"].shift(1).rolling(24, min_periods=1).mean()

    hourly = hourly.dropna().reset_index(drop=True)
    logger.info(f"Built hourly time series: {len(hourly)} hourly buckets.")
    return hourly


def train_and_evaluate_forecaster(
    hourly_df: pd.DataFrame,
    test_ratio: float = 0.25,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Train and evaluate hourly footfall forecasters using chronological split."""
    split_idx = int(len(hourly_df) * (1.0 - test_ratio))
    train_df = hourly_df.iloc[:split_idx].copy()
    test_df = hourly_df.iloc[split_idx:].copy()

    X_train = train_df[FORECAST_FEATURES]
    y_train = train_df["footfall_count"].astype(float)
    X_test = test_df[FORECAST_FEATURES]
    y_test = test_df["footfall_count"].astype(float)

    candidates = {
        "RidgeBaseline": Pipeline([
            ("scaler", StandardScaler()),
            ("model", Ridge(alpha=1.0, random_state=random_state)),
        ]),
        "RandomForest": Pipeline([
            ("scaler", StandardScaler()),
            ("model", RandomForestRegressor(n_estimators=120, max_depth=8, random_state=random_state)),
        ]),
        "GradientBoosting": Pipeline([
            ("scaler", StandardScaler()),
            ("model", GradientBoostingRegressor(
                n_estimators=120, learning_rate=0.06, max_depth=4, random_state=random_state
            )),
        ]),
    }

    comparison: Dict[str, Dict[str, float]] = {}
    best_name = ""
    best_rmse = float("inf")
    best_pipeline = None
    best_preds = None

    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        preds = np.clip(pipe.predict(X_test), 0.0, None)

        rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
        mae = float(mean_absolute_error(y_test, preds))
        r2 = float(r2_score(y_test, preds))

        # Safe MAPE (excluding zero actuals)
        nonzero = y_test > 0
        mape = float(np.mean(np.abs((y_test[nonzero] - preds[nonzero]) / y_test[nonzero])) * 100) if nonzero.any() else 0.0

        comparison[name] = {
            "test_rmse": round(rmse, 3),
            "test_mae": round(mae, 3),
            "test_r2": round(r2, 3),
            "test_mape_pct": round(mape, 2),
        }
        logger.info(f"[{name}] Test RMSE={rmse:.3f} | MAE={mae:.3f} | R2={r2:.3f} | MAPE={mape:.1f}%")

        if rmse < best_rmse:
            best_rmse = rmse
            best_name = name
            best_pipeline = pipe
            best_preds = preds

    return {
        "best_model_name": best_name,
        "pipeline": best_pipeline,
        "feature_names": FORECAST_FEATURES,
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "comparison": comparison,
        "test_actual": y_test.tolist(),
        "test_predicted": [round(float(x), 2) for x in best_preds],
        "test_timestamps": test_df["timestamp_hour"].dt.strftime("%Y-%m-%d %H:%M").tolist(),
    }


def save_forecaster_model(
    bundle: Dict[str, Any],
    output_dir: Optional[Path] = None,
) -> Tuple[Path, Path]:
    """Save serialized forecaster model (.joblib) and evaluation summary JSON."""
    if output_dir is None:
        output_dir = ROOT_DIR / "models"
    output_dir.mkdir(parents=True, exist_ok=True)

    model_path = output_dir / "footfall_forecaster.joblib"
    joblib.dump(
        {
            "best_model_name": bundle["best_model_name"],
            "pipeline": bundle["pipeline"],
            "feature_names": bundle["feature_names"],
        },
        model_path,
    )

    metrics_path = output_dir / "forecaster_training_summary.json"
    summary = {
        "best_model": bundle["best_model_name"],
        "train_rows": bundle["train_rows"],
        "test_rows": bundle["test_rows"],
        "features": bundle["feature_names"],
        "test_comparison": bundle["comparison"],
        "sample_predictions": [
            {"timestamp": ts, "actual": a, "predicted": p}
            for ts, a, p in zip(
                bundle["test_timestamps"][:24],
                bundle["test_actual"][:24],
                bundle["test_predicted"][:24],
            )
        ],
    }
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    logger.info(f"Saved forecaster model to {model_path}")
    return model_path, metrics_path
