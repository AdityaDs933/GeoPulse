"""
Model Evaluation & Explainable AI (XAI) Module for GeoPulse.

Provides rigorous post-training model auditing and decision transparency:
1. Exact Linear SHAP Attributions for the Site Suitability Pipeline:
   Because StandardScaler centers features at their training mean E[X_j],
   the exact Shapley value under feature independence is:
       phi_j(x) = w_j * (x_j - mu_j) / sigma_j
   with sum_j phi_j(x) + base_value == predicted_score(x) exactly.
2. Permutation Importance & Residual Diagnostics for the Footfall Forecaster
   on the chronological hold-out test set.
3. Publication-grade evaluation visualizations and JSON audit report.
"""

from datetime import datetime
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from src.config import ROOT_DIR
from src.models.train_footfall_forecaster import FORECAST_FEATURES

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def compute_suitability_shap(
    suit_bundle: Dict[str, Any],
    df_master: pd.DataFrame,
) -> Dict[str, Any]:
    """Compute global and local SHAP-style additive feature attributions
    for the trained suitability scoring pipeline.
    """
    pipeline = suit_bundle["pipeline"]
    feature_names: List[str] = suit_bundle["feature_names"]
    X = df_master[feature_names].copy().fillna(0.0)

    scaler = pipeline.named_steps["scaler"]
    estimator = pipeline.named_steps["model"]
    X_scaled = scaler.transform(X)
    preds = np.clip(pipeline.predict(X), 0.0, 100.0)

    if hasattr(estimator, "coef_"):
        # Exact Linear SHAP values: coef_j * z_j
        base_value = float(estimator.intercept_)
        shap_matrix = X_scaled * estimator.coef_
        method = "Exact Linear SHAP"
    else:
        # Fallback for tree ensembles: centered permutation-weighted proxy
        base_value = float(np.mean(preds))
        importances = getattr(estimator, "feature_importances_", np.ones(len(feature_names)) / len(feature_names))
        z_signed = np.sign(X_scaled) * np.abs(X_scaled)
        raw_attr = z_signed * importances
        row_sums = raw_attr.sum(axis=1, keepdims=True)
        row_sums = np.where(row_sums == 0, 1.0, row_sums)
        shap_matrix = raw_attr / row_sums * (preds - base_value)[:, None]
        method = "Tree Attribution Proxy"

    # Global importance: mean(|phi_j|)
    mean_abs_shap = np.abs(shap_matrix).mean(axis=0)
    global_importance = sorted(
        [
            {"feature": feat, "mean_abs_shap": round(float(val), 3)}
            for feat, val in zip(feature_names, mean_abs_shap)
        ],
        key=lambda d: d["mean_abs_shap"],
        reverse=True,
    )

    # Local explanations per POI
    local_explanations = []
    for idx, row in df_master.reset_index(drop=True).iterrows():
        contribs = {
            feat: round(float(shap_matrix[idx, j]), 3)
            for j, feat in enumerate(feature_names)
        }
        sorted_drivers = sorted(contribs.items(), key=lambda kv: abs(kv[1]), reverse=True)
        local_explanations.append({
            "poi_id": row.get("poi_id", f"poi_{idx}"),
            "name": row.get("name", f"POI {idx}"),
            "actual_score": round(float(row.get("suitability_score", preds[idx])), 2),
            "predicted_score": round(float(preds[idx]), 2),
            "base_value": round(base_value, 2),
            "top_drivers": [
                {"feature": f, "contribution": v} for f, v in sorted_drivers[:5]
            ],
            "all_contributions": contribs,
        })

    return {
        "model_name": suit_bundle["best_model_name"],
        "attribution_method": method,
        "base_value": round(base_value, 3),
        "global_feature_importance": global_importance,
        "local_explanations": local_explanations,
    }


def evaluate_forecaster_with_importance(
    fc_bundle: Dict[str, Any],
    hourly_df: pd.DataFrame,
    test_ratio: float = 0.25,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Run hold-out test evaluation, residual diagnostics, and permutation
    feature importance on the trained footfall forecaster.
    """
    split_idx = int(len(hourly_df) * (1.0 - test_ratio))
    test_df = hourly_df.iloc[split_idx:].copy()

    feature_names: List[str] = fc_bundle["feature_names"]
    pipeline = fc_bundle["pipeline"]

    X_test = test_df[feature_names]
    y_test = test_df["footfall_count"].astype(float).values
    preds = np.clip(pipeline.predict(X_test), 0.0, None)
    residuals = y_test - preds

    rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
    mae = float(mean_absolute_error(y_test, preds))
    r2 = float(r2_score(y_test, preds))
    nonzero = y_test > 0
    mape = float(np.mean(np.abs(residuals[nonzero] / y_test[nonzero])) * 100) if nonzero.any() else 0.0

    perm = permutation_importance(
        pipeline, X_test, y_test, n_repeats=15, random_state=random_state, scoring="neg_root_mean_squared_error"
    )
    perm_importance = sorted(
        [
            {
                "feature": feat,
                "importance_mean": round(float(m), 3),
                "importance_std": round(float(s), 3),
            }
            for feat, m, s in zip(feature_names, perm.importances_mean, perm.importances_std)
        ],
        key=lambda d: d["importance_mean"],
        reverse=True,
    )

    return {
        "model_name": fc_bundle["best_model_name"],
        "test_rows": len(test_df),
        "metrics": {
            "rmse": round(rmse, 3),
            "mae": round(mae, 3),
            "r2": round(r2, 3),
            "mape_pct": round(mape, 2),
        },
        "residual_diagnostics": {
            "mean_error": round(float(np.mean(residuals)), 3),
            "std_error": round(float(np.std(residuals)), 3),
            "min_error": round(float(np.min(residuals)), 3),
            "max_error": round(float(np.max(residuals)), 3),
        },
        "permutation_importance": perm_importance,
        "timestamps": test_df["timestamp_hour"].dt.strftime("%m-%d %H:00").tolist(),
        "actual": y_test.tolist(),
        "predicted": [round(float(x), 2) for x in preds],
        "residuals": [round(float(x), 2) for x in residuals],
    }


def plot_evaluation_figures(
    suit_eval: Dict[str, Any],
    fc_eval: Dict[str, Any],
    figures_dir: Optional[Path] = None,
) -> Dict[str, Path]:
    """Render and save model evaluation & SHAP explainability charts."""
    if figures_dir is None:
        figures_dir = ROOT_DIR / "reports" / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    # 1. Suitability Global SHAP + Top Site Local Breakdown
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))

    top_global = suit_eval["global_feature_importance"][:8][::-1]
    feats = [d["feature"] for d in top_global]
    vals = [d["mean_abs_shap"] for d in top_global]
    ax1.barh(feats, vals, color="#0284C7", height=0.6)
    ax1.set_title(f"Global SHAP Feature Importance ({suit_eval['model_name']})", fontweight="bold")
    ax1.set_xlabel("Mean |SHAP Contribution| (Score Points)")
    ax1.grid(True, axis="x", linestyle=":", alpha=0.6)

    # Top-scoring POI local drivers
    top_poi = max(suit_eval["local_explanations"], key=lambda x: x["predicted_score"])
    drivers = top_poi["top_drivers"][::-1]
    d_feats = [d["feature"] for d in drivers]
    d_vals = [d["contribution"] for d in drivers]
    d_colors = ["#0D9488" if v >= 0 else "#DC2626" for v in d_vals]

    ax2.barh(d_feats, d_vals, color=d_colors, height=0.55)
    ax2.axvline(0.0, color="#334155", linewidth=1)
    ax2.set_title(f"Top Site Drivers: {top_poi['name'][:26]}\n(Score: {top_poi['predicted_score']}/100)", fontweight="bold")
    ax2.set_xlabel("SHAP Point Contribution vs. Base")
    ax2.grid(True, axis="x", linestyle=":", alpha=0.6)

    fig.tight_layout(pad=1.5)
    shap_path = figures_dir / "05_suitability_shap_drivers.png"
    fig.savefig(shap_path, dpi=200)
    plt.close(fig)

    # 2. Footfall Forecaster Actual vs Predicted + Residual Distribution
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))

    x_idx = np.arange(len(fc_eval["actual"]))
    ax1.plot(x_idx, fc_eval["actual"], color="#0F172A", linewidth=1.8, label="Actual Hourly Footfall")
    ax1.plot(x_idx, fc_eval["predicted"], color="#0284C7", linewidth=1.8, linestyle="--", label=f"Predicted ({fc_eval['model_name']})")
    ax1.set_title(f"Hold-Out Footfall Forecast (R² = {fc_eval['metrics']['r2']:.3f}, MAE = {fc_eval['metrics']['mae']:.2f})", fontweight="bold")
    ax1.set_xlabel("Hold-Out Test Hours")
    ax1.set_ylabel("Hourly Footfall Pings")
    ax1.legend(loc="upper right")
    ax1.grid(True, linestyle=":", alpha=0.6)

    ax2.hist(fc_eval["residuals"], bins=18, color="#0D9488", alpha=0.75, edgecolor="white")
    ax2.axvline(0.0, color="#DC2626", linestyle="--", linewidth=1.5, label="Zero Error")
    ax2.set_title(f"Forecast Residual Distribution (Mean = {fc_eval['residual_diagnostics']['mean_error']:.2f})", fontweight="bold")
    ax2.set_xlabel("Residual Error (Actual - Predicted)")
    ax2.set_ylabel("Frequency (Hours)")
    ax2.legend()
    ax2.grid(True, linestyle=":", alpha=0.6)

    fig.tight_layout(pad=1.5)
    fc_path = figures_dir / "06_footfall_forecast_evaluation.png"
    fig.savefig(fc_path, dpi=200)
    plt.close(fig)

    return {"shap_drivers": shap_path, "forecast_eval": fc_path}


def save_model_evaluation_report(
    suit_eval: Dict[str, Any],
    fc_eval: Dict[str, Any],
    suit_cv_summary: Dict[str, Any],
    fc_cv_summary: Dict[str, Any],
    output_path: Optional[Path] = None,
) -> Path:
    """Persist complete model evaluation and explainability report to JSON."""
    if output_path is None:
        output_path = ROOT_DIR / "reports" / "model_evaluation_report.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    report = {
        "project": "GeoPulse",
        "generated_at": datetime.now().isoformat(),
        "suitability_model_evaluation": {
            "best_model": suit_eval["model_name"],
            "attribution_method": suit_eval["attribution_method"],
            "base_value": suit_eval["base_value"],
            "cv_comparison": suit_cv_summary.get("cv_comparison", {}),
            "global_shap_importance": suit_eval["global_feature_importance"],
            "top_3_site_explanations": sorted(
                suit_eval["local_explanations"],
                key=lambda x: x["predicted_score"],
                reverse=True,
            )[:3],
        },
        "footfall_forecaster_evaluation": {
            "best_model": fc_eval["model_name"],
            "test_rows": fc_eval["test_rows"],
            "holdout_metrics": fc_eval["metrics"],
            "model_comparison": fc_cv_summary.get("test_comparison", {}),
            "residual_diagnostics": fc_eval["residual_diagnostics"],
            "permutation_importance": fc_eval["permutation_importance"],
        },
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    logger.info(f"Saved Model Evaluation Report to {output_path}")
    return output_path
