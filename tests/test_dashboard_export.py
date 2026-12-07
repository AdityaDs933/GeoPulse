"""
Unit tests for Dashboard Data Export Bridge (Day 9).
"""

import json
from scripts.export_dashboard_data import build_dashboard_payload, export_dashboard_files


def test_build_dashboard_payload():
    payload = build_dashboard_payload()
    assert payload["metadata"]["total_pois"] == 15
    assert payload["metadata"]["total_pings"] == 6636
    assert len(payload["pois"]) == 15
    assert len(payload["hex_cells"]) == 22
    assert len(payload["diurnal_curve"]["hours"]) == 24
    assert len(payload["forecast_series"]["actual"]) == len(payload["forecast_series"]["predicted"])
    assert len(payload["shap_global"]) > 0
    assert len(payload["simulator_model"]["coef"]) == len(payload["simulator_model"]["feature_names"])


def test_export_dashboard_files():
    json_path, js_path = export_dashboard_files()
    assert json_path.exists()
    assert js_path.exists()
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["kpis"]["total_footfall"] == 6636
