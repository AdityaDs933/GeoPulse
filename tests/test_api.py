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
