"""
Unit tests for MLOps Data Drift Monitor (Sprint Day 3).
"""

import copy
from src.models.drift_monitor import compute_city_drift_report


def _sample_payload():
    return {
        "pois": [
            {
                "total_pings": 440,
                "dpi": 0.37,
                "mean_dwell_minutes": 15.0,
                "footfall_volatility_index": 0.24,
                "weekend_uplift_ratio": 1.40,
                "catchment_efficiency": 0.025,
            },
            {
                "total_pings": 460,
                "dpi": 0.39,
                "mean_dwell_minutes": 16.0,
                "footfall_volatility_index": 0.22,
                "weekend_uplift_ratio": 1.42,
                "catchment_efficiency": 0.027,
            },
        ],
        "simulator_model": {
            "model_name": "RidgeBaseline",
            "feature_names": [
                "total_pings", "dpi", "mean_dwell_minutes",
                "footfall_volatility_index", "weekend_uplift_ratio", "catchment_efficiency",
            ],
            "scaler_mean": [450.0, 0.38, 15.5, 0.23, 1.41, 0.026],
            "scaler_scale": [15.0, 0.02, 1.0, 0.03, 0.10, 0.005],
        },
    }


def test_drift_monitor_healthy():
    report = compute_city_drift_report("bengaluru", _sample_payload())
    assert report["overall_status"] == "HEALTHY"
    assert report["retraining_recommended"] is False
    assert report["max_abs_z_score"] < 1.0


def test_drift_monitor_detects_high_drift():
    shifted = copy.deepcopy(_sample_payload())
    # Inject significant DPI and footfall shift (> 2 std devs)
    for poi in shifted["pois"]:
        poi["dpi"] = 0.65
        poi["total_pings"] = 600
    report = compute_city_drift_report("bengaluru", shifted)
    assert report["overall_status"] == "HIGH_DRIFT"
    assert report["retraining_recommended"] is True
    assert report["max_abs_z_score"] >= 2.0
