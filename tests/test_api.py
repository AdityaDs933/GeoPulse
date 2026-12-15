"""
Unit & Integration Tests for GeoPulse FastAPI REST Backend (Week 3).
"""

from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)


def test_api_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "bengaluru" in body["available_cities"]
    assert "pune" in body["available_cities"]


def test_api_cities():
    resp = client.get("/api/cities")
    assert resp.status_code == 200
    cities = resp.json()
    keys = {c["city_key"] for c in cities}
    assert {"bengaluru", "pune"}.issubset(keys)


def test_api_dashboard_bengaluru_and_pune():
    for city in ["bengaluru", "pune"]:
        resp = client.get(f"/api/dashboard/{city}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["metadata"]["city_key"] == city
        assert len(data["pois"]) >= 10
        assert len(data["hex_cells"]) >= 10


def test_api_dashboard_unknown_city():
    resp = client.get("/api/dashboard/atlantis")
    assert resp.status_code == 404


def test_api_simulate_endpoint():
    payload = {
        "city_key": "pune",
        "category": "cafe",
        "latitude": 18.5255,
        "longitude": 73.8415,
        "radius_m": 300,
    }
    resp = client.post("/api/simulate", json=payload)
    assert resp.status_code == 200
    res = resp.json()
    assert res["city_key"] == "pune"
    assert 0.0 <= res["predicted_suitability_score"] <= 100.0
    assert res["estimated_weekly_visitors"] >= 120
    assert res["cannibalization_risk"] in {"Low", "Moderate", "High"}


def test_api_benchmark_endpoint():
    resp = client.get("/api/benchmark")
    assert resp.status_code == 200
    data = resp.json()
    assert "cities" in data
    keys = {c["city_key"] for c in data["cities"]}
    assert {"bengaluru", "pune"}.issubset(keys)
    for city in data["cities"]:
        assert city["total_footfall"] > 0
        assert 0.0 <= city["forecast_r2"] <= 1.0


def test_api_forecast_next24h():
    wd = client.post("/api/forecast/next24h", json={"city_key": "bengaluru", "is_weekend": False, "base_staff": 4})
    we = client.post("/api/forecast/next24h", json={"city_key": "bengaluru", "is_weekend": True, "base_staff": 4})
    assert wd.status_code == 200 and we.status_code == 200

    wd_data = wd.json()
    we_data = we.json()
    assert len(wd_data["schedule"]) == 24
    assert we_data["total_predicted_pings"] > wd_data["total_predicted_pings"]
    assert wd_data["peak_staff_required"] == 6  # ceil(4 * 1.5)
    assert all(s["demand_tier"] in {"Peak Surge", "Moderate", "Off-Peak"} for s in wd_data["schedule"])


def test_api_monitoring_health():
    resp = client.get("/api/monitoring/health?city_key=bengaluru")
    assert resp.status_code == 200
    data = resp.json()
    assert data["city_key"] == "bengaluru"
    assert data["overall_status"] in {"HEALTHY", "MODERATE_DRIFT", "HIGH_DRIFT"}
    assert len(data["features"]) >= 4
