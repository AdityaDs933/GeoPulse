# GeoPulse: Hyper-Local Retail Mobility Analytics

[![GeoPulse CI Pipeline](https://github.com/AdityaDs933/GeoPulse/actions/workflows/ci.yml/badge.svg)](https://github.com/AdityaDs933/GeoPulse/actions/workflows/ci.yml)

**GeoPulse** is an end-to-end geospatial data analytics, machine learning, and FastAPI decision-support platform built during the **Data Associate L1 Internship at Infotact Solutions** (Ref: `ITS/DA/1825`). It transforms urban mobility telemetry and OpenStreetMap retail Points of Interest (POIs) across **Bengaluru** and **Pune** into explainable store site-selection scores, hourly footfall forecasts, curated SQLite BI views, and an interactive **"What-If" Retail Placement Simulator**.

---

## Key Analytical & Engineering Highlights

- **Multi-City Corridor Coverage:**
  - **Bengaluru (Koramangala & Indiranagar):** `6,636` cleaned pings, `450` devices, `15` retail POIs, `22` Resolution-9 hex cells, `45` catchment polygons.
  - **Pune (FC Road & Koregaon Park):** `5,287` cleaned pings, `450` devices, `12` retail POIs, `23` Resolution-9 hex cells, `36` catchment polygons.
- **Shopper Intent Segmentation:** `37.4%` Engaged Shoppers ($\ge 15\text{ mins}$) vs. `62.6%` Passersby via our **Dwell-to-Passerby Index (DPI)**.
- **Temporal Dynamics:** `1.41×` weekend uplift and `19:00` peak commercial hour (`77.75×` over 03:00 trough).
- **Predictive ML & Explainable AI:**
  - **Site Suitability (`RidgeBaseline`):** 5-Fold CV `R² = 0.543` (Bengaluru) / `0.881` (Pune) with **Exact Linear SHAP** feature attributions.
  - **Hourly Footfall Forecaster:** Chronological hold-out **`R² = 0.876`** (`RandomForest`, Bengaluru) and **`R² = 0.800`** (`GradientBoosting`, Pune).
- **Production FastAPI Performance:** Sub-12ms P95 latency across all endpoints (`/api/simulate` P95 = `3.82 ms`, `338.7 req/s`).

---

## System Architecture

```text
OpenStreetMap POIs + Mobility Telemetry (Bengaluru & Pune)
        │
        ▼  Pydantic v2 Data Contracts (src/data/schemas.py)
Cleaning, Anomaly Filtering & Apache Parquet (src/data/cleaner.py)
        │
        ├──► Hexagonal Spatial Binning & Catchments (src/features/spatial_grid.py, catchment.py)
        ├──► 12+ Retail KPIs & Master Matrix (src/features/mobility_metrics.py)
        ├──► SQLite Analytical DB & BI Views (scripts/export_sql_views.py)
        │
        ▼
ML Training & Exact Linear SHAP Explainability (src/models/)
        │
        ▼
FastAPI REST Engine (src/api/main.py) + Interactive Leaflet/Chart.js Dashboard (index.html)
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Multi-City Pipeline & SQL Views
```bash
python scripts/run_multicity_pipeline.py
python scripts/export_sql_views.py
```

### 3. Launch the FastAPI Server & Interactive Dashboard
```bash
uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```
Open:
- **Multi-City Dashboard:** `http://127.0.0.1:8000/`
- **Swagger API Docs:** `http://127.0.0.1:8000/docs`
- **Health Probe:** `http://127.0.0.1:8000/api/health`

### 4. Run the Full Automated Test Suite
```bash
python -m pytest tests -v
```

### 5. Container / Cloud Deployment
See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for **Docker** and **Render** (`render.yaml`) instructions.

---

## Infotact Solutions Deliverables

| Deliverable | Artifact |
|---|---|
| **Source Code & API** | Modular `src/` package, `src/api/main.py`, & interactive frontend (`index.html`, `app.js`) |
| **Model Evaluation Results** | [reports/model_evaluation_report.json](reports/model_evaluation_report.json) & SHAP/Forecast figures |
| **API Latency Benchmark** | [reports/api_latency_benchmark.json](reports/api_latency_benchmark.json) |
| **Final Project Report (PDF)** | [reports/GeoPulse_Final_Project_Report.pdf](reports/GeoPulse_Final_Project_Report.pdf) |
| **Presentation Deck (PPTX)** | [reports/GeoPulse_Mentor_Review_Presentation.pptx](reports/GeoPulse_Mentor_Review_Presentation.pptx) |
| **Hinglish Technical Guide** | [reports/GeoPulse_Project_DeepDive_Hinglish.pdf](reports/GeoPulse_Project_DeepDive_Hinglish.pdf) |
