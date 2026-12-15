"""
MLOps Data & Feature Drift Monitor for GeoPulse (Sprint Day 3).

Detects statistical distribution shift in incoming retail mobility features
relative to the trained suitability model's baseline training statistics
(mean and standard deviation). Computes Standardized Mean Shift (Z-score)
and classifies drift severity:
    |z| < 1.0  -> HEALTHY
    1.0 <= |z| < 2.0 -> MODERATE_DRIFT
    |z| >= 2.0 -> HIGH_DRIFT (Retraining Recommended)
"""

from datetime import datetime
from typing import Any, Dict, List
import numpy as np

MONITORED_FEATURES: List[str] = [
    "total_pings",
    "dpi",
    "mean_dwell_minutes",
    "footfall_volatility_index",
    "weekend_uplift_ratio",
    "catchment_efficiency",
]


def compute_city_drift_report(city_key: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate feature distribution drift for a city's POIs against the
    trained Ridge model's baseline scaler statistics.
    """
    pois = payload.get("pois", [])
    sim_model = payload.get("simulator_model", {})
    feature_names: List[str] = sim_model.get("feature_names", [])
    scaler_mean: List[float] = sim_model.get("scaler_mean", [])
    scaler_scale: List[float] = sim_model.get("scaler_scale", [])

    idx_map = {name: i for i, name in enumerate(feature_names)}
    feature_checks: List[Dict[str, Any]] = []
    max_abs_z = 0.0

    for feat in MONITORED_FEATURES:
        if feat not in idx_map or not pois:
            continue
        i = idx_map[feat]
        baseline_mean = float(scaler_mean[i])
        baseline_std = float(scaler_scale[i]) or 1.0

        current_vals = [float(p.get(feat, baseline_mean)) for p in pois]
        current_mean = float(np.mean(current_vals))
        z_shift = (current_mean - baseline_mean) / baseline_std
        abs_z = abs(z_shift)
        max_abs_z = max(max_abs_z, abs_z)

        if abs_z >= 2.0:
            status = "HIGH_DRIFT"
        elif abs_z >= 1.0:
            status = "MODERATE_DRIFT"
        else:
            status = "HEALTHY"

        feature_checks.append({
            "feature": feat,
            "baseline_mean": round(baseline_mean, 4),
            "current_mean": round(current_mean, 4),
            "z_score_shift": round(z_shift, 3),
            "status": status,
        })

    if max_abs_z >= 2.0:
        overall_status = "HIGH_DRIFT"
    elif max_abs_z >= 1.0:
        overall_status = "MODERATE_DRIFT"
    else:
        overall_status = "HEALTHY"

    return {
        "city_key": city_key,
        "checked_at": datetime.now().isoformat(),
        "model_name": sim_model.get("model_name", "RidgeBaseline"),
        "sample_size_pois": len(pois),
        "overall_status": overall_status,
        "max_abs_z_score": round(max_abs_z, 3),
        "retraining_recommended": overall_status == "HIGH_DRIFT",
        "features": feature_checks,
    }
