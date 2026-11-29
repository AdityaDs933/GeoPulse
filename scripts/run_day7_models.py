"""
Day 7 Execution Script: Machine Learning Modeling (Site Suitability & Footfall Forecasting).
Trains candidate models, compares baseline vs ensemble performance, and saves artifacts.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.config import ROOT_DIR
from src.models.train_suitability_model import (
    train_and_compare_suitability_models,
    save_suitability_model,
)
from src.models.train_footfall_forecaster import (
    build_hourly_timeseries,
    train_and_evaluate_forecaster,
    save_forecaster_model,
)


def run_pipeline():
    print("=" * 60)
    print("GeoPulse Day 7: Predictive ML Modeling Pipeline")
    print("=" * 60)

    proc_dir = ROOT_DIR / "data" / "processed"

    # 1. Load Master Feature Matrix & Telemetry
    print("\n[Step 1/4] Loading Processed Analytical Datasets...")
    df_master = pd.read_parquet(proc_dir / "retail_features_master.parquet")
    df_telemetry = pd.read_parquet(proc_dir / "clean_mobility_telemetry.parquet")
    print(f" -> Master Feature Matrix: {df_master.shape[0]} POIs x {df_master.shape[1]} features")
    print(f" -> Clean Telemetry: {len(df_telemetry):,} records")

    # 2. Train & Compare Suitability Scoring Models
    print("\n[Step 2/4] Training Retail Site Suitability Models (5-Fold CV)...")
    suit_bundle = train_and_compare_suitability_models(df_master)
    suit_model_path, suit_metrics_path = save_suitability_model(suit_bundle)
    print(f" -> Winner: {suit_bundle['best_model_name']}")
    for name, m in suit_bundle["comparison"].items():
        print(f"    {name:18s} | CV RMSE: {m['cv_rmse']:6.3f} | MAE: {m['cv_mae']:6.3f} | R2: {m['cv_r2']:6.3f}")

    # 3. Build Hourly Time Series & Train Footfall Forecaster
    print("\n[Step 3/4] Training Hourly Footfall Forecaster (Chronological Split)...")
    hourly_df = build_hourly_timeseries(df_telemetry)
    fc_bundle = train_and_evaluate_forecaster(hourly_df, test_ratio=0.25)
    fc_model_path, fc_metrics_path = save_forecaster_model(fc_bundle)
    print(f" -> Train Buckets: {fc_bundle['train_rows']}h | Test Buckets: {fc_bundle['test_rows']}h")
    print(f" -> Winner: {fc_bundle['best_model_name']}")
    for name, m in fc_bundle["comparison"].items():
        print(
            f"    {name:18s} | Test RMSE: {m['test_rmse']:6.3f} | MAE: {m['test_mae']:6.3f} "
            f"| R2: {m['test_r2']:6.3f} | MAPE: {m['test_mape_pct']:5.1f}%"
        )

    # 4. Summary of Saved Artifacts
    print("\n[Step 4/4] Saved Model Artifacts:")
    print(f" -> {suit_model_path}")
    print(f" -> {suit_metrics_path}")
    print(f" -> {fc_model_path}")
    print(f" -> {fc_metrics_path}")
    print("\nDay 7 Machine Learning Modeling completed successfully!")


if __name__ == "__main__":
    run_pipeline()
