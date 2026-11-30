"""
Day 8 Execution Script: Model Evaluation, SHAP Explainability & Performance Audit.
Loads trained models and processed datasets, computes SHAP attributions and
permutation importances, renders evaluation figures, and exports the audit report.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import joblib
import pandas as pd

from src.config import ROOT_DIR
from src.models.train_footfall_forecaster import build_hourly_timeseries
from src.models.explainability import (
    compute_suitability_shap,
    evaluate_forecaster_with_importance,
    plot_evaluation_figures,
    save_model_evaluation_report,
)


def run_pipeline():
    print("=" * 60)
    print("GeoPulse Day 8: Model Evaluation & SHAP Explainability Audit")
    print("=" * 60)

    proc_dir = ROOT_DIR / "data" / "processed"
    models_dir = ROOT_DIR / "models"

    # 1. Load models & datasets
    print("\n[Step 1/4] Loading Serialized Models & Processed Data...")
    suit_bundle = joblib.load(models_dir / "suitability_model.joblib")
    fc_bundle = joblib.load(models_dir / "footfall_forecaster.joblib")

    with open(models_dir / "suitability_training_summary.json", "r") as f:
        suit_cv_summary = json.load(f)
    with open(models_dir / "forecaster_training_summary.json", "r") as f:
        fc_cv_summary = json.load(f)

    df_master = pd.read_parquet(proc_dir / "retail_features_master.parquet")
    df_telemetry = pd.read_parquet(proc_dir / "clean_mobility_telemetry.parquet")
    hourly_df = build_hourly_timeseries(df_telemetry)

    # 2. Suitability SHAP Explainability
    print("\n[Step 2/4] Computing SHAP Feature Attributions (Suitability Model)...")
    suit_eval = compute_suitability_shap(suit_bundle, df_master)
    print(f" -> Method: {suit_eval['attribution_method']} | Base Value: {suit_eval['base_value']}")
    print(" -> Top-5 Global Location Drivers:")
    for item in suit_eval["global_feature_importance"][:5]:
        print(f"    {item['feature']:28s} | Mean |SHAP|: {item['mean_abs_shap']:.3f}")

    # 3. Forecaster Hold-Out & Permutation Importance
    print("\n[Step 3/4] Auditing Footfall Forecaster & Permutation Importance...")
    fc_eval = evaluate_forecaster_with_importance(fc_bundle, hourly_df, test_ratio=0.25)
    m = fc_eval["metrics"]
    print(f" -> Hold-Out Metrics: R2={m['r2']:.3f} | RMSE={m['rmse']:.3f} | MAE={m['mae']:.3f} | MAPE={m['mape_pct']:.1f}%")
    print(" -> Top-4 Permutation Drivers:")
    for item in fc_eval["permutation_importance"][:4]:
        print(f"    {item['feature']:20s} | Importance: {item['importance_mean']:.3f} +/- {item['importance_std']:.3f}")

    # 4. Save Evaluation Figures & JSON Report
    print("\n[Step 4/4] Exporting Evaluation Figures & Audit Report...")
    fig_paths = plot_evaluation_figures(suit_eval, fc_eval)
    report_path = save_model_evaluation_report(suit_eval, fc_eval, suit_cv_summary, fc_cv_summary)
    for k, p in fig_paths.items():
        print(f" -> Figure saved: {p.name}")
    print(f" -> Audit Report: {report_path}")

    print("\nDay 8 Model Evaluation & Explainability completed successfully!")


if __name__ == "__main__":
    run_pipeline()
