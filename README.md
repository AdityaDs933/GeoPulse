# GeoPulse: Hyper-Local Retail Mobility Analytics

[![GeoPulse CI Pipeline](https://github.com/AdityaDs933/GeoPulse/actions/workflows/ci.yml/badge.svg)](https://github.com/AdityaDs933/GeoPulse/actions/workflows/ci.yml)

**GeoPulse** is an end-to-end geospatial data analytics and machine learning platform built during the **Data Associate L1 Internship at Infotact Solutions** (Ref: `ITS/DA/1825`). It transforms raw urban mobility telemetry and OpenStreetMap retail Points of Interest (POIs) into explainable store site-selection scores, hourly footfall forecasts, and an interactive **"What-If" Retail Placement Simulator**.

---

## Key Analytical Highlights (Bengaluru Corridor)

- **6,636** cleaned mobility pings across **450** distinct devices and **15** retail POIs (Koramangala & Indiranagar).
- **37.4% Engaged Shoppers vs. 62.6% Passersby** segmented via a **15-minute Dwell-to-Passerby Index (DPI)**.
- **1.41× Weekend Uplift** and **19:00 Peak Hour** (`77.75×` over 03:00 trough).
- **22 Resolution-9 Hexagonal Cells** and **45 Concentric Catchment Polygons** (Primary 60%, Secondary 85%, Tertiary 100%).
- **ML Site Suitability Scorer (`RidgeBaseline`):** 5-Fold CV `RMSE = 6.527`, `R² = 0.543` with **Exact Linear SHAP** attributions.
- **Hourly Footfall Forecaster (`RandomForest`):** Chronological hold-out **`R² = 0.876`**, **`MAE = 3.780` pings/hr**.

---

## System Architecture

```text
OpenStreetMap POIs + Mobility Telemetry
        │
        ▼  Pydantic v2 Data Contracts (src/data/schemas.py)
Cleaning, Anomaly Filtering & Apache Parquet (src/data/cleaner.py)
        │
        ├──► Hexagonal Spatial Binning & Catchments (src/features/spatial_grid.py, catchment.py)
        ├──► 12+ Retail KPIs & Master Matrix (src/features/mobility_metrics.py)
        │
        ▼
ML Training & Exact Linear SHAP Explainability (src/models/)
        │
        ▼
Interactive Leaflet + Chart.js Dashboard & What-If Simulator (index.html, app.js)
```

---

## Project Structure

```text
GeoPulse/
├── .github/workflows/ci.yml           # Automated Pytest & pipeline CI/CD
├── config/config.yaml                 # City bounding boxes & simulation settings
├── data/
│   ├── raw/                           # Raw OSM POIs & telemetry CSVs
│   └── processed/                     # Columnar Parquet, GeoJSON & dashboard JSON
├── models/                            # Training summaries & serialized .joblib models
├── notebooks/
│   └── 01_exploratory_data_analysis.ipynb
├── reports/
│   ├── figures/                       # 6 publication-grade EDA & ML charts
│   ├── GeoPulse_Final_Project_Report.md
│   ├── GeoPulse_Presentation_Deck.md
│   ├── GeoPulse_Project_DeepDive_Hinglish.pdf
│   ├── data_quality_report.json
│   ├── eda_statistical_summary.json
│   └── model_evaluation_report.json
├── scripts/                           # Day-by-day executable pipeline scripts
├── src/
│   ├── data/                          # Schemas, OSM loader, mobility generator, cleaner
│   ├── features/                      # Spatial hex grid, catchments, mobility KPIs
│   ├── models/                        # Suitability scorer, forecaster, SHAP explainability
│   └── visualization/                 # Publication chart engine
├── tests/                             # Comprehensive Pytest unit & integration suite
├── index.html                         # Interactive Dashboard & What-If Simulator
├── styles.css
├── app.js
└── dashboard_data.js
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the End-to-End Analytics Pipeline
```bash
python scripts/run_day2_ingestion.py
python scripts/run_day3_cleaning.py
python scripts/run_day4_eda.py
python scripts/run_day5_spatial.py
python scripts/run_day6_features.py
python scripts/run_day7_models.py
python scripts/run_day8_evaluation.py
python scripts/export_dashboard_data.py
```

### 3. Run the Automated Test Suite
```bash
python -m pytest tests -v
```

### 4. Launch the Interactive Dashboard
Open `index.html` directly in any modern browser (uses `dashboard_data.js` so no backend server is required), or serve locally:
```bash
python -m http.server 8000
```

---

## Internship Deliverables

| Deliverable | Artifact |
|---|---|
| **Source Code** | Modular `src/` package & interactive frontend (`index.html`, `app.js`) |
| **Model Evaluation Results** | [reports/model_evaluation_report.json](reports/model_evaluation_report.json) & SHAP/Forecast figures |
| **Project Report** | [reports/GeoPulse_Final_Project_Report.md](reports/GeoPulse_Final_Project_Report.md) |
| **Presentation Deck** | [reports/GeoPulse_Presentation_Deck.md](reports/GeoPulse_Presentation_Deck.md) |
| **Project Documentation** | [README.md](README.md) & [GeoPulse_Project_DeepDive_Hinglish.pdf](reports/GeoPulse_Project_DeepDive_Hinglish.pdf) |
