"""
Week 3 Multi-City Analytics Pipeline Runner for GeoPulse.
Generates, cleans, hex-bins, models, and exports dashboard payloads for all
configured cities (Bengaluru and Pune) into:
  - data/processed/cities/{city}_dashboard.json
  - dashboard_data.js (exposing window.GEOPULSE_CITIES & window.GEOPULSE_DATA)
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from src.config import load_config, ROOT_DIR
from src.data.osm_loader import fetch_pois
from src.data.mobility_generator import generate_mobility_telemetry
from src.data.cleaner import classify_time_slot
from src.features.spatial_grid import assign_hex_cells, compute_hex_density
from src.features.catchment import compute_poi_footfall_radius, export_catchment_geojson
from src.features.mobility_metrics import build_master_feature_matrix
from src.models.train_suitability_model import train_and_compare_suitability_models
from src.models.train_footfall_forecaster import build_hourly_timeseries, train_and_evaluate_forecaster
from src.models.explainability import compute_suitability_shap, evaluate_forecaster_with_importance
from src.visualization.eda_visualizer import compute_statistical_summary


def run_city_pipeline(city_key: str, seed: int = 42) -> Dict[str, Any]:
    """Run the full end-to-end GeoPulse pipeline for a single configured city."""
    config = load_config()
    city_info = config["locations"]["cities"][city_key]
    bbox = city_info["bbox"]
    min_lat, min_lon, max_lat, max_lon = bbox

    # 1. Fetch & Clean POIs
    pois = fetch_pois(city_key)
    df_pois = pd.DataFrame([p.model_dump() for p in pois])
    df_pois["rating"] = df_pois["rating"].fillna(4.0).astype(float)
    df_pois["brand"] = df_pois["brand"].fillna("Independent Store").astype(str)

    # 2. Generate & Clean Mobility Telemetry
    df_tel = generate_mobility_telemetry(pois, num_devices=450, days=14, seed=seed)
    df_tel["timestamp"] = pd.to_datetime(df_tel["timestamp"])
    in_bounds = (
        (df_tel["latitude"] >= min_lat) & (df_tel["latitude"] <= max_lat) &
        (df_tel["longitude"] >= min_lon) & (df_tel["longitude"] <= max_lon)
    )
    df_tel = df_tel[in_bounds].copy()
    df_tel["date"] = df_tel["timestamp"].dt.date
    df_tel["hour"] = df_tel["timestamp"].dt.hour
    df_tel["day_of_week"] = df_tel["timestamp"].dt.dayofweek
    df_tel["day_name"] = df_tel["timestamp"].dt.day_name()
    df_tel["time_slot"] = df_tel["hour"].apply(classify_time_slot)
    df_tel["visitor_type"] = np.where(df_tel["dwell_time_minutes"] < 15.0, "Passerby", "Engaged Shopper")

    # 3. Spatial Hex-Binning & Catchments
    df_tel = assign_hex_cells(df_tel, resolution=9, output_col="hex_id_r9")
    df_hex = compute_hex_density(df_tel, hex_col="hex_id_r9")
    df_catchment = compute_poi_footfall_radius(df_tel, df_pois)

    tmp_geo = ROOT_DIR / "data" / "processed" / "cities" / f"{city_key}_catchments.geojson"
    export_catchment_geojson(df_catchment, output_path=tmp_geo)
    with open(tmp_geo, "r", encoding="utf-8") as f:
        catchment_geojson = json.load(f)

    # 4. Feature Engineering & EDA Summary
    df_master = build_master_feature_matrix(df_tel, df_pois, df_catchment)
    eda_summary = compute_statistical_summary(df_tel, df_pois)

    # 5. ML Training & SHAP Explainability
    suit_bundle = train_and_compare_suitability_models(df_master)
    suit_eval = compute_suitability_shap(suit_bundle, df_master)

    hourly_df = build_hourly_timeseries(df_tel)
    fc_bundle = train_and_evaluate_forecaster(hourly_df, test_ratio=0.25)
    fc_eval = evaluate_forecaster_with_importance(fc_bundle, hourly_df, test_ratio=0.25)

    shap_by_poi = {item["poi_id"]: item for item in suit_eval["local_explanations"]}

    poi_records = []
    for _, r in df_master.sort_values("suitability_score", ascending=False).iterrows():
        pid = r["poi_id"]
        local_shap = shap_by_poi.get(pid, {})
        poi_records.append({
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

    weekday_df = df_tel[~df_tel["is_weekend"]]
    weekend_df = df_tel[df_tel["is_weekend"]]
    w_hourly = weekday_df.groupby("hour").size() / 10.0
    we_hourly = weekend_df.groupby("hour").size() / 4.0

    diurnal = {
        "hours": [f"{h:02d}:00" for h in range(24)],
        "weekday_avg": [round(float(w_hourly.get(h, 0.0)), 1) for h in range(24)],
        "weekend_avg": [round(float(we_hourly.get(h, 0.0)), 1) for h in range(24)],
    }

    hex_cells = [
        {
            "hex_id": r["hex_id_r9"],
            "lat": round(float(r["centroid_lat"]), 6),
            "lon": round(float(r["centroid_lon"]), 6),
            "total_pings": int(r["total_pings"]),
            "unique_devices": int(r["unique_devices"]),
            "mean_dwell_minutes": round(float(r["mean_dwell_minutes"]), 2),
            "shopper_ratio": round(float(r["shopper_ratio"]), 3),
            "density_rank": round(float(r["footfall_density_rank"]), 1),
        }
        for _, r in df_hex.iterrows()
    ]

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

    presets = (
        [
            {"label": "Koramangala 4th", "lat": 12.9360, "lon": 77.6245},
            {"label": "Indiranagar 100ft", "lat": 12.9735, "lon": 77.6418},
            {"label": "Koramangala Edge", "lat": 12.9270, "lon": 77.6320},
        ]
        if city_key == "bengaluru"
        else [
            {"label": "FC Road Hub", "lat": 18.5255, "lon": 73.8415},
            {"label": "Koregaon Park", "lat": 18.5375, "lon": 73.8935},
            {"label": "MG Road Camp", "lat": 18.5175, "lon": 73.8785},
        ]
    )

    return {
        "metadata": {
            "project": "GeoPulse",
            "city_key": city_key,
            "city": city_info["name"],
            "center": [city_info["center_lat"], city_info["center_lon"]],
            "zoom": 13,
            "total_pings": int(len(df_tel)),
            "total_pois": int(len(df_master)),
            "distinct_devices": int(eda_summary["record_metrics"]["distinct_devices"]),
            "observation_days": 14,
            "presets": presets,
        },
        "kpis": {
            "total_footfall": int(len(df_tel)),
            "top_site_name": poi_records[0]["name"],
            "top_site_score": poi_records[0]["suitability_score"],
            "peak_hour": f"{eda_summary['temporal_dynamics']['peak_hour_24h']:02d}:00",
            "weekend_uplift": eda_summary["temporal_dynamics"]["weekend_uplift_multiplier"],
            "mean_dwell_minutes": eda_summary["dwell_time_distribution"]["mean_minutes"],
            "shopper_dpi_pct": round(eda_summary["dwell_time_distribution"]["shopper_ratio"] * 100, 1),
        },
        "pois": poi_records,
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
        "shap_global": suit_eval["global_feature_importance"],
        "simulator_model": simulator_model,
    }


def export_all_cities():
    cities_dir = ROOT_DIR / "data" / "processed" / "cities"
    cities_dir.mkdir(parents=True, exist_ok=True)

    all_payloads: Dict[str, Any] = {}
    for idx, city_key in enumerate(["bengaluru", "pune"]):
        print(f"[{idx+1}/2] Running multi-city pipeline for '{city_key}'...")
        payload = run_city_pipeline(city_key, seed=42 + idx * 10)
        all_payloads[city_key] = payload
        out_json = cities_dir / f"{city_key}_dashboard.json"
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        print(f" -> {city_key}: {payload['metadata']['total_pois']} POIs, "
              f"{payload['metadata']['total_pings']} pings, "
              f"Forecast R2={payload['forecast_series']['metrics']['r2']}")

    js_path = ROOT_DIR / "dashboard_data.js"
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("// Auto-generated by scripts/run_multicity_pipeline.py\n")
        f.write("window.GEOPULSE_CITIES = ")
        json.dump(all_payloads, f)
        f.write(";\nwindow.GEOPULSE_DATA = window.GEOPULSE_CITIES.bengaluru;\n")
    print(f"Exported multi-city bundle: {js_path}")


if __name__ == "__main__":
    export_all_cities()
