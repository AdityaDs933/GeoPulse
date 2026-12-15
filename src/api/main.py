"""
FastAPI REST Backend for GeoPulse (Week 3).
Serves multi-city geospatial analytics payloads and live server-side
What-If retail site simulation inference.
"""

from functools import lru_cache
import json
import math
import os
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.config import ROOT_DIR, load_config
from src.features.spatial_grid import haversine_distance
from src.models.drift_monitor import compute_city_drift_report

CITIES_DIR = ROOT_DIR / "data" / "processed" / "cities"

GEOPULSE_ENV = os.getenv("GEOPULSE_ENV", "development")
RAW_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*")
ALLOWED_ORIGINS = [o.strip() for o in RAW_ORIGINS.split(",") if o.strip()]

app = FastAPI(
    title="GeoPulse Spatial Intelligence API",
    description="Hyper-Local Retail Mobility Analytics & What-If Site Selection Engine",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SimulateRequest(BaseModel):
    city_key: str = Field(default="bengaluru", description="Target city key (bengaluru or pune)")
    category: str = Field(default="cafe", description="Proposed retail category")
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    radius_m: int = Field(default=300, ge=100, le=1000)


class SimulateResponse(BaseModel):
    city_key: str
    proposed_category: str
    latitude: float
    longitude: float
    catchment_radius_m: int
    predicted_suitability_score: float
    estimated_weekly_visitors: int
    estimated_engaged_shoppers: int
    estimated_dpi: float
    same_category_competitors: int
    all_nearby_stores: int
    cannibalization_risk: str
    model_used: str


class ForecastRequest(BaseModel):
    city_key: str = Field(default="bengaluru")
    is_weekend: bool = Field(default=False)
    base_staff: int = Field(default=4, ge=1, le=50)


class HourlyStaffSlot(BaseModel):
    hour: str
    predicted_pings: float
    demand_tier: str
    recommended_staff: int


class ForecastResponse(BaseModel):
    city_key: str
    day_type: str
    total_predicted_pings: float
    peak_hour: str
    peak_staff_required: int
    schedule: List[HourlyStaffSlot]


@lru_cache(maxsize=8)
def _load_city_payload(city_key: str) -> Dict[str, Any]:
    city_file = CITIES_DIR / f"{city_key.lower()}_dashboard.json"
    if not city_file.exists():
        raise HTTPException(status_code=404, detail=f"City '{city_key}' data not found.")
    with open(city_file, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    available = [p.stem.replace("_dashboard", "") for p in CITIES_DIR.glob("*_dashboard.json")] if CITIES_DIR.exists() else []
    return {
        "status": "ok",
        "service": "GeoPulse FastAPI",
        "version": app.version,
        "environment": GEOPULSE_ENV,
        "available_cities": sorted(available),
    }


@app.get("/api/cities")
def list_cities() -> List[Dict[str, Any]]:
    config = load_config()
    cities = config["locations"]["cities"]
    return [
        {
            "city_key": key,
            "name": info["name"],
            "center": [info["center_lat"], info["center_lon"]],
        }
        for key, info in cities.items()
    ]


@app.get("/api/dashboard/{city_key}")
def get_city_dashboard(city_key: str) -> Dict[str, Any]:
    return _load_city_payload(city_key)


@app.get("/api/benchmark")
def get_cross_city_benchmark() -> Dict[str, Any]:
    """Return side-by-side KPI and ML performance comparison across all available cities."""
    available = sorted(
        [p.stem.replace("_dashboard", "") for p in CITIES_DIR.glob("*_dashboard.json")]
    ) if CITIES_DIR.exists() else []

    cities_summary = []
    for city_key in available:
        data = _load_city_payload(city_key)
        cities_summary.append({
            "city_key": city_key,
            "city_name": data["metadata"]["city"],
            "total_pois": data["metadata"]["total_pois"],
            "total_footfall": data["kpis"]["total_footfall"],
            "shopper_dpi_pct": data["kpis"]["shopper_dpi_pct"],
            "mean_dwell_minutes": data["kpis"]["mean_dwell_minutes"],
            "peak_hour": data["kpis"]["peak_hour"],
            "weekend_uplift": data["kpis"]["weekend_uplift"],
            "top_site_name": data["kpis"]["top_site_name"],
            "top_site_score": data["kpis"]["top_site_score"],
            "forecast_model": data["forecast_series"]["model_name"],
            "forecast_r2": data["forecast_series"]["metrics"]["r2"],
        })

    return {"cities": cities_summary}


@app.post("/api/simulate", response_model=SimulateResponse)
def simulate_store_placement(req: SimulateRequest) -> SimulateResponse:
    payload = _load_city_payload(req.city_key)
    hex_cells = payload["hex_cells"]
    pois = payload["pois"]
    m = payload["simulator_model"]

    est_footfall_14d = 0.0
    weighted_dpi_sum = 0.0
    weight_total = 0.0

    for cell in hex_cells:
        d = haversine_distance(req.latitude, req.longitude, cell["lat"], cell["lon"])
        if d <= req.radius_m * 1.5:
            w = 1.0 / max(50.0, d)
            est_footfall_14d += cell["total_pings"] * math.exp(-d / (req.radius_m * 0.9))
            weighted_dpi_sum += cell["shopper_ratio"] * w
            weight_total += w

    weekly_visitors = max(120, round(est_footfall_14d / 2.0))
    avg_dpi = (weighted_dpi_sum / weight_total) if weight_total > 0 else 0.35
    engaged_shoppers = round(weekly_visitors * avg_dpi)

    same_cat_comp = 0
    all_nearby = 0
    for poi in pois:
        d = haversine_distance(req.latitude, req.longitude, poi["latitude"], poi["longitude"])
        if d <= req.radius_m:
            all_nearby += 1
            if poi["category"] == req.category:
                same_cat_comp += 1

    risk_level = "High" if same_cat_comp >= 2 else ("Moderate" if same_cat_comp == 1 else "Low")

    feature_vector = {
        "total_pings": min(600.0, max(200.0, weekly_visitors * 1.1)),
        "dpi": avg_dpi,
        "mean_dwell_minutes": 15.0 + (avg_dpi - 0.37) * 20.0,
        "footfall_volatility_index": 0.23,
        "weekend_uplift_ratio": 1.41,
        "peak_hour_concentration": 0.33,
        "evening_dominance_score": 0.40,
        "same_category_competitors": float(same_cat_comp),
        "competitor_density_score": (same_cat_comp / all_nearby) if all_nearby > 0 else 0.0,
        "catchment_efficiency": (weekly_visitors * 2.0) / (math.pi * (req.radius_m * 0.3) ** 2),
        "repeat_visitor_ratio": 0.44,
        "primary_radius_m": req.radius_m * 0.25,
        "rating": 4.4,
    }

    raw_score = float(m["intercept"])
    for idx, fname in enumerate(m["feature_names"]):
        val = feature_vector.get(fname, 0.0)
        scale = m["scaler_scale"][idx] or 1.0
        z = (val - m["scaler_mean"][idx]) / scale
        raw_score += m["coef"][idx] * z

    predicted_score = round(max(0.0, min(100.0, raw_score)), 1)

    return SimulateResponse(
        city_key=req.city_key,
        proposed_category=req.category,
        latitude=round(req.latitude, 6),
        longitude=round(req.longitude, 6),
        catchment_radius_m=req.radius_m,
        predicted_suitability_score=predicted_score,
        estimated_weekly_visitors=weekly_visitors,
        estimated_engaged_shoppers=engaged_shoppers,
        estimated_dpi=round(avg_dpi, 3),
        same_category_competitors=same_cat_comp,
        all_nearby_stores=all_nearby,
        cannibalization_risk=risk_level,
        model_used=m["model_name"],
    )


@app.post("/api/forecast/next24h", response_model=ForecastResponse)
def forecast_next_24h(req: ForecastRequest) -> ForecastResponse:
    """Generate a 24-hour footfall demand and shift-staffing schedule."""
    payload = _load_city_payload(req.city_key)
    diurnal = payload["diurnal_curve"]
    hours = diurnal["hours"]
    series = diurnal["weekend_avg"] if req.is_weekend else diurnal["weekday_avg"]

    max_val = max(series) if series else 1.0
    schedule: List[HourlyStaffSlot] = []

    for h_label, val in zip(hours, series):
        ratio = val / max(1e-6, max_val)
        if ratio >= 0.70:
            tier = "Peak Surge"
            staff = math.ceil(req.base_staff * 1.5)
        elif ratio >= 0.35:
            tier = "Moderate"
            staff = req.base_staff
        else:
            tier = "Off-Peak"
            staff = max(1, math.floor(req.base_staff * 0.5))

        schedule.append(
            HourlyStaffSlot(
                hour=h_label,
                predicted_pings=round(float(val), 1),
                demand_tier=tier,
                recommended_staff=staff,
            )
        )

    peak_idx = max(range(len(series)), key=lambda i: series[i]) if series else 0
    return ForecastResponse(
        city_key=req.city_key,
        day_type="Weekend" if req.is_weekend else "Weekday",
        total_predicted_pings=round(float(sum(series)), 1),
        peak_hour=hours[peak_idx],
        peak_staff_required=max(s.recommended_staff for s in schedule),
        schedule=schedule,
    )


@app.get("/api/monitoring/health")
def get_model_drift_health(city_key: str = "bengaluru") -> Dict[str, Any]:
    """MLOps endpoint returning feature drift diagnostics and model readiness."""
    payload = _load_city_payload(city_key)
    return compute_city_drift_report(city_key, payload)


# Mount static frontend last so /api/* routes take priority
app.mount("/", StaticFiles(directory=str(ROOT_DIR), html=True), name="static")
