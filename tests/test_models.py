"""
Unit tests for Day 7: Site Suitability Model & Hourly Footfall Forecaster.
"""

from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import pytest

from src.models.train_suitability_model import (
    SUITABILITY_FEATURES,
    prepare_suitability_data,
    train_and_compare_suitability_models,
    predict_suitability_score,
)
from src.models.train_footfall_forecaster import (
    FORECAST_FEATURES,
    build_hourly_timeseries,
    train_and_evaluate_forecaster,
)


@pytest.fixture
def sample_master_df():
    """Create a synthetic 15-POI feature matrix for suitability modeling."""
    rng = np.random.default_rng(42)
    n = 15
    dpi = rng.uniform(0.30, 0.45, n)
    pings = rng.integers(380, 500, n)
    vol = rng.uniform(0.18, 0.32, n)
    score = np.clip(40 + (dpi - 0.35) * 180 + (pings - 420) * 0.15 - vol * 30, 0, 100)

    return pd.DataFrame({
        "poi_id": [f"poi_{i}" for i in range(n)],
        "total_pings": pings,
        "dpi": dpi,
        "mean_dwell_minutes": rng.uniform(12.0, 20.0, n),
        "footfall_volatility_index": vol,
        "weekend_uplift_ratio": rng.uniform(1.2, 1.7, n),
        "peak_hour_concentration": rng.uniform(0.28, 0.38, n),
        "evening_dominance_score": rng.uniform(0.35, 0.45, n),
        "same_category_competitors": rng.integers(0, 3, n),
        "competitor_density_score": rng.uniform(0.0, 0.6, n),
        "catchment_efficiency": rng.uniform(0.015, 0.035, n),
        "repeat_visitor_ratio": rng.uniform(0.35, 0.55, n),
        "primary_radius_m": rng.uniform(45.0, 65.0, n),
        "rating": rng.uniform(4.1, 4.8, n),
        "suitability_score": score.round(1),
    })


@pytest.fixture
def sample_hourly_telemetry():
    """Create 7 days of hourly ping telemetry with diurnal pattern."""
    rng = np.random.default_rng(7)
    start = datetime(2026, 11, 1, 0, 0, 0)
    rows = []
    for h in range(24 * 7):
        ts = start + timedelta(hours=h)
        hour = ts.hour
        # Evening peak around hour 19
        count = int(5 + 25 * np.exp(-((hour - 19) ** 2) / 18.0) + rng.integers(0, 4))
        for j in range(count):
            rows.append({
                "ping_id": f"p_{h}_{j}",
                "timestamp": (ts + timedelta(minutes=int(rng.integers(0, 59)))).isoformat(),
            })
    return pd.DataFrame(rows)


def test_prepare_suitability_data(sample_master_df):
    X, y, cols = prepare_suitability_data(sample_master_df)
    assert len(X) == 15
    assert len(y) == 15
    assert cols == SUITABILITY_FEATURES


def test_suitability_training_and_prediction(sample_master_df):
    bundle = train_and_compare_suitability_models(sample_master_df, n_splits=5)
    assert bundle["best_model_name"] in {"RidgeBaseline", "RandomForest", "GradientBoosting"}
    assert len(bundle["comparison"]) == 3

    preds = predict_suitability_score(bundle, sample_master_df)
    assert len(preds) == 15
    assert (preds >= 0.0).all()
    assert (preds <= 100.0).all()


def test_build_hourly_timeseries(sample_hourly_telemetry):
    hourly = build_hourly_timeseries(sample_hourly_telemetry)
    for col in FORECAST_FEATURES + ["footfall_count"]:
        assert col in hourly.columns
    assert not hourly[FORECAST_FEATURES].isnull().any().any()


def test_forecaster_training(sample_hourly_telemetry):
    hourly = build_hourly_timeseries(sample_hourly_telemetry)
    bundle = train_and_evaluate_forecaster(hourly, test_ratio=0.25)
    assert bundle["best_model_name"] in {"RidgeBaseline", "RandomForest", "GradientBoosting"}
    assert bundle["train_rows"] > bundle["test_rows"]
    assert len(bundle["test_predicted"]) == bundle["test_rows"]
    # Predicted footfall must be non-negative
    assert all(p >= 0.0 for p in bundle["test_predicted"])
