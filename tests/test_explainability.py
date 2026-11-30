"""
Unit tests for Day 8: Model Evaluation & SHAP Explainability.
"""

from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import pytest

from src.models.train_suitability_model import train_and_compare_suitability_models
from src.models.train_footfall_forecaster import build_hourly_timeseries, train_and_evaluate_forecaster
from src.models.explainability import (
    compute_suitability_shap,
    evaluate_forecaster_with_importance,
    plot_evaluation_figures,
)


@pytest.fixture
def trained_bundles():
    rng = np.random.default_rng(11)
    n = 15
    dpi = rng.uniform(0.30, 0.45, n)
    pings = rng.integers(380, 500, n)
    vol = rng.uniform(0.18, 0.32, n)
    score = np.clip(40 + (dpi - 0.35) * 180 + (pings - 420) * 0.15 - vol * 30, 0, 100)

    df_master = pd.DataFrame({
        "poi_id": [f"poi_{i}" for i in range(n)],
        "name": [f"Store {i}" for i in range(n)],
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
    suit_bundle = train_and_compare_suitability_models(df_master, n_splits=5)

    start = datetime(2026, 11, 1, 0, 0, 0)
    rows = []
    for h in range(24 * 6):
        ts = start + timedelta(hours=h)
        count = int(5 + 20 * np.exp(-((ts.hour - 19) ** 2) / 18.0) + rng.integers(0, 3))
        for j in range(count):
            rows.append({"ping_id": f"p_{h}_{j}", "timestamp": ts.isoformat()})
    hourly_df = build_hourly_timeseries(pd.DataFrame(rows))
    fc_bundle = train_and_evaluate_forecaster(hourly_df, test_ratio=0.25)

    return suit_bundle, df_master, fc_bundle, hourly_df


def test_suitability_shap_additivity(trained_bundles):
    suit_bundle, df_master, _, _ = trained_bundles
    shap_res = compute_suitability_shap(suit_bundle, df_master)

    assert len(shap_res["global_feature_importance"]) == len(suit_bundle["feature_names"])
    assert len(shap_res["local_explanations"]) == len(df_master)

    # Check exact additivity: base_value + sum(contributions) ~= predicted_score
    first = shap_res["local_explanations"][0]
    total_attr = shap_res["base_value"] + sum(first["all_contributions"].values())
    assert pytest.approx(first["predicted_score"], abs=0.15) == np.clip(total_attr, 0.0, 100.0)


def test_forecaster_evaluation_and_plots(tmp_path, trained_bundles):
    suit_bundle, df_master, fc_bundle, hourly_df = trained_bundles
    suit_eval = compute_suitability_shap(suit_bundle, df_master)
    fc_eval = evaluate_forecaster_with_importance(fc_bundle, hourly_df, test_ratio=0.25)

    assert "rmse" in fc_eval["metrics"]
    assert "permutation_importance" in fc_eval
    assert len(fc_eval["permutation_importance"]) > 0

    figs = plot_evaluation_figures(suit_eval, fc_eval, figures_dir=tmp_path)
    assert figs["shap_drivers"].exists() and figs["shap_drivers"].stat().st_size > 1000
    assert figs["forecast_eval"].exists() and figs["forecast_eval"].stat().st_size > 1000
