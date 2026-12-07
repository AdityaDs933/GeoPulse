"""
Dashboard Data Export Bridge for GeoPulse (Day 9).
Packages processed Parquet datasets, GeoJSON catchments, EDA summaries,
and Model Evaluation / SHAP reports into:
  - data/processed/dashboard_data.json
  - dashboard_data.js (for zero-CORS local file:// and HTTP loading)
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import joblib
import numpy as np
import pandas as pd

from src.config import ROOT_DIR
from src.models.train_footfall_forecaster import build_hourly_timeseries
from src.models.explainability import compute_suitability_shap, evaluate_forecaster_with_importance


def build_dashboard_payload() -> Dict[str, Any]:
    """Assemble the unified JSON payload for the GeoPulse web dashboard."""
    proc_dir = ROOT_DIR / "data" / "processed"
    models_dir = ROOT_DIR / "models"
    reports_dir = ROOT_DIR / "reports"

    df_master = pd.read_parquet(proc_dir / "retail_features_master.parquet")
    df_telemetry = pd.read_parquet(proc_dir / "clean_mobility_telemetry.parquet")
    df_hex = pd.read_parquet(proc_dir / "hex_density_r9.parquet")

    with open(proc_dir / "catchment_zones.geojson", "r", encoding="utf-8") as f:
        catchment_geojson = json.load(f)

    with open(reports_dir / "eda_statistical_summary.json", "r", encoding="utf-8") as f:
        eda_summary = json.load(f)

    with open(reports_dir / "model_evaluation_report.json", "r", encoding="utf-8") as f:
        eval_report = json.load(f)

    # Load models for live SHAP & forecaster test series
    suit_bundle = joblib.load(models_dir / "suitability_model.joblib")
    fc_bundle = joblib.load(models_dir / "footfall_forecaster.joblib")

    suit_eval = compute_suitability_shap(suit_bundle, df_master)
    hourly_df = build_hourly_timeseries(df_telemetry)
    fc_eval = evaluate_forecaster_with_importance(fc_bundle, hourly_df, test_ratio=0.25)

    # Map local SHAP explanations by poi_id
    shap_by_poi = {
        item["poi_id"]: item for item in suit_eval["local_explanations"]
    }

    # Build POI records
    pois = []
    for _, r in df_master.sort_values("suitability_score", ascending=False).iterrows():
        pid = r["poi_id"]
        local_shap = shap_by_poi.get(pid, {})
        pois.append({
            "poi_id": pid,
            "name": r["name"],
            "category": r["category"],
            "brand": r["brand"],
            "latitude": float(r["latitude"]),
            "longitude": float(r["longitude"]),
            "rating": float(r["rating"]),
            "total_pings": int(r["total_pings"]),
            "engaged_shoppers": int(r["engaged_shoppers"]),
            "dpi": round(float(r["dpi"]), 4),
            "mean_dwell_minutes": round(float(r["mean_dwell_minutes"]), 2),
            "footfall_volatility_index": round(float(r["footfall_volatility_index"]), 4),
            "weekend_uplift_ratio": round(float(r["weekend_uplift_ratio"]), 3),
            "evening_dominance_score": round(float(r["evening_dominance_score"]), 3),
            "same_category_competitors": int(r["same_category_competitors"]),
            "catchment_efficiency": round(float(r["catchment_efficiency"]), 6),
            "repeat_visitor_ratio": round(float(r["repeat_visitor_ratio"]), 4),
            "primary_radius_m": round(float(r["primary_radius_m"]), 1),
            "secondary_radius_m": round(float(r["secondary_radius_m"]), 1),
            "suitability_score": round(float(r["suitability_score"]), 1),
            "predicted_score": local_shap.get("predicted_score", round(float(r["suitability_score"]), 1)),
            "top_drivers": local_shap.get("top_drivers", []),
        })

    # Build Diurnal 24h Curve (Weekday vs Weekend daily avg)
    weekday_df = df_telemetry[~df_telemetry["is_weekend"]]
    weekend_df = df_telemetry[df_telemetry["is_weekend"]]
    w_hourly = weekday_df.groupby("hour").size() / 10.0
    we_hourly = weekend_df.groupby("hour").size() / 4.0

    diurnal = {
        "hours": [f"{h:02d}:00" for h in range(24)],
        "weekday_avg": [round(float(w_hourly.get(h, 0.0)), 1) for h in range(24)],
        "weekend_avg": [round(float(we_hourly.get(h, 0.0)), 1) for h in range(24)],
    }

    # Build Hex Density list
    hex_cells = []
    for _, r in df_hex.iterrows():
        hex_cells.append({
            "hex_id": r["hex_id_r9"],
            "lat": round(float(r["centroid_lat"]), 6),
            "lon": round(float(r["centroid_lon"]), 6),
            "total_pings": int(r["total_pings"]),
            "unique_devices": int(r["unique_devices"]),
            "mean_dwell_minutes": round(float(r["mean_dwell_minutes"]), 2),
            "shopper_ratio": round(float(r["shopper_ratio"]), 3),
            "density_rank": round(float(r["footfall_density_rank"]), 1),
        })

    # Extract Ridge model parameters for client-side What-If simulation
    scaler = suit_bundle["pipeline"].named_steps["scaler"]
    model = suit_bundle["pipeline"].named_steps["model"]
    simulator_model = {
        "model_name": suit_bundle["best_model_name"],
        "feature_names": suit_bundle["feature_names"],
        "scaler_mean": [round(float(v), 6) for v in scaler.mean_],
        "scaler_scale": [round(float(v), 6) for v in scaler.scale_],
        "coef": [round(float(v), 6) for v in model.coef_] if hasattr(model, "coef_") else [],
        "intercept": round(float(model.intercept_), 6) if hasattr(model, "intercept_") else 50.0,
    }

    payload = {
        "metadata": {
            "project": "GeoPulse",
            "city": "Bengaluru (Koramangala & Indiranagar)",
            "center": [12.9540, 77.6330],
            "zoom": 13,
            "total_pings": int(len(df_telemetry)),
            "total_pois": int(len(df_master)),
            "distinct_devices": int(eda_summary["record_metrics"]["distinct_devices"]),
            "observation_days": 14,
        },
        "kpis": {
            "total_footfall": int(len(df_telemetry)),
            "top_site_name": pois[0]["name"],
            "top_site_score": pois[0]["suitability_score"],
            "peak_hour": f"{eda_summary['temporal_dynamics']['peak_hour_24h']:02d}:00",
            "weekend_uplift": eda_summary["temporal_dynamics"]["weekend_uplift_multiplier"],
            "mean_dwell_minutes": eda_summary["dwell_time_distribution"]["mean_minutes"],
            "shopper_dpi_pct": round(eda_summary["dwell_time_distribution"]["shopper_ratio"] * 100, 1),
        },
        "pois": pois,
        "hex_cells": hex_cells,
        "catchment_geojson": catchment_geojson,
        "diurnal_curve": diurnal,
        "forecast_series": {
            "model_name": fc_eval["model_name"],
            "metrics": fc_eval["metrics"],
            "timestamps": fc_eval["timestamps"],
            "actual": fc_eval["actual"],
            "predicted": fc_eval["predicted"],
        },
        "shap_global": eval_report["suitability_model_evaluation"]["global_shap_importance"],
        "simulator_model": simulator_model,
    }
    return payload


def export_dashboard_files() -> tuple[Path, Path]:
    """Write JSON and JS wrapper files for the dashboard."""
    payload = build_dashboard_payload()

    json_path = ROOT_DIR / "data" / "processed" / "dashboard_data.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    js_path = ROOT_DIR / "dashboard_data.js"
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("// Auto-generated by scripts/export_dashboard_data.py\n")
        f.write("window.GEOPULSE_DATA = ")
        json.dump(payload, f)
        f.write(";\n")

    print(f"Exported dashboard JSON: {json_path}")
    print(f"Exported dashboard JS:   {js_path}")
    return json_path, js_path


if __name__ == "__main__":
    export_dashboard_files()
