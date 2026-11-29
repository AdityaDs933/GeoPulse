"""
Retail Site Suitability Scoring Model for GeoPulse.

Trains and evaluates regression models (Ridge, Random Forest, Gradient Boosting)
to predict a 0-100 retail site suitability score from spatial, temporal, and
mobility features. Uses K-Fold Cross-Validation to compare baseline and
ensemble models, and persists the best model pipeline with joblib.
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
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.config import ROOT_DIR

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

SUITABILITY_FEATURES: List[str] = [
    "total_pings",
    "dpi",
    "mean_dwell_minutes",
    "footfall_volatility_index",
    "weekend_uplift_ratio",
    "peak_hour_concentration",
    "evening_dominance_score",
    "same_category_competitors",
    "competitor_density_score",
    "catchment_efficiency",
    "repeat_visitor_ratio",
    "primary_radius_m",
    "rating",
]

TARGET_COL = "suitability_score"


def prepare_suitability_data(
    df_master: pd.DataFrame,
    feature_cols: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, pd.Series, List[str]]:
    """Extract and validate feature matrix X and target vector y."""
    cols = feature_cols or [c for c in SUITABILITY_FEATURES if c in df_master.columns]
    X = df_master[cols].copy().fillna(0.0)
    y = df_master[TARGET_COL].copy().astype(float)
    return X, y, cols


def train_and_compare_suitability_models(
    df_master: pd.DataFrame,
    n_splits: int = 5,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Train and cross-validate multiple regression models for site suitability.

    Returns a dictionary containing the best model pipeline, feature names,
    and cross-validated comparison metrics across all candidate models.
    """
    X, y, feature_names = prepare_suitability_data(df_master)
    effective_splits = min(n_splits, len(X))
    cv = KFold(n_splits=effective_splits, shuffle=True, random_state=random_state)

    candidates = {
        "RidgeBaseline": Pipeline([
            ("scaler", StandardScaler()),
            ("model", Ridge(alpha=1.0, random_state=random_state)),
        ]),
        "RandomForest": Pipeline([
            ("scaler", StandardScaler()),
            ("model", RandomForestRegressor(n_estimators=100, max_depth=4, random_state=random_state)),
        ]),
        "GradientBoosting": Pipeline([
            ("scaler", StandardScaler()),
            ("model", GradientBoostingRegressor(
                n_estimators=80, learning_rate=0.08, max_depth=3, random_state=random_state
            )),
        ]),
    }

    results: Dict[str, Dict[str, float]] = {}
    best_name = ""
    best_rmse = float("inf")
    best_pipeline = None

    for name, pipe in candidates.items():
        oof_preds = cross_val_predict(pipe, X, y, cv=cv)
        rmse = float(np.sqrt(mean_squared_error(y, oof_preds)))
        mae = float(mean_absolute_error(y, oof_preds))
        r2 = float(r2_score(y, oof_preds))

        results[name] = {
            "cv_rmse": round(rmse, 3),
            "cv_mae": round(mae, 3),
            "cv_r2": round(r2, 3),
        }
        logger.info(f"[{name}] CV RMSE={rmse:.3f} | MAE={mae:.3f} | R2={r2:.3f}")

        if rmse < best_rmse:
            best_rmse = rmse
            best_name = name
            best_pipeline = pipe

    # Fit the winning model on the full dataset for deployment
    best_pipeline.fit(X, y)

    return {
        "best_model_name": best_name,
        "pipeline": best_pipeline,
        "feature_names": feature_names,
        "comparison": results,
    }


def predict_suitability_score(model_bundle: Dict[str, Any], features_df: pd.DataFrame) -> np.ndarray:
    """Predict suitability scores (clipped to [0, 100]) using a saved model bundle."""
    feature_names = model_bundle["feature_names"]
    X = features_df[feature_names].copy().fillna(0.0)
    preds = model_bundle["pipeline"].predict(X)
    return np.clip(preds, 0.0, 100.0).round(2)


def save_suitability_model(
    model_bundle: Dict[str, Any],
    output_dir: Optional[Path] = None,
) -> Tuple[Path, Path]:
    """Persist trained suitability model bundle (.joblib) and comparison JSON."""
    if output_dir is None:
        output_dir = ROOT_DIR / "models"
    output_dir.mkdir(parents=True, exist_ok=True)

    model_path = output_dir / "suitability_model.joblib"
    joblib.dump(model_bundle, model_path)

    metrics_path = output_dir / "suitability_training_summary.json"
    summary = {
        "best_model": model_bundle["best_model_name"],
        "features": model_bundle["feature_names"],
        "cv_comparison": model_bundle["comparison"],
    }
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    logger.info(f"Saved suitability model to {model_path}")
    return model_path, metrics_path
