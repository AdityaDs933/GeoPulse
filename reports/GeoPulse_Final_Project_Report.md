# GeoPulse: Hyper-Local Retail Mobility Analytics
## Final Internship Project Report

**Organization:** Infotact Solutions (Electronic City, Bengaluru, Karnataka)  
**Intern:** Aditya Singh (`adityapc933@gmail.com`)  
**Role:** Data Associate L1 Intern — Data Analytics Domain  
**Reference ID:** `ITS/DA/1825`  
**Project Duration:** 10 November 2026 – 10 December 2026  

---

## 1. Executive Summary

Physical retail expansion carries substantial capital expenditure risk (₹50 Lakh – ₹2 Crore per store lease and fit-out). Traditional site selection relies heavily on subjective footfall observation ("gut feeling"), which frequently mistakes high-volume transit commuters for genuine retail shoppers.

**GeoPulse** resolves this challenge by building an end-to-end **Hyper-Local Retail Mobility Analytics** platform focused on Bengaluru's premier retail corridors (**Koramangala** and **Indiranagar**). Across **6,636 mobility telemetry pings** from **450 distinct devices** and **15 retail Points of Interest (POIs)** over a 14-day observation window, GeoPulse:
- Separates rapid sidewalk passersby (**62.6%**) from high-intent engaged shoppers (**37.4%**) using a **15-minute Dwell-to-Passerby Index (DPI)**.
- Quantifies a **1.41× weekend footfall uplift** and identifies **19:00** as the peak commercial hour (**77.75×** over the 03:00 trough).
- Discretizes coordinates into **22 Resolution-9 hexagonal spatial cells** (~174m edge) and models **45 concentric catchment zones** (Primary 60%, Secondary 85%, Tertiary 100%).
- Trains and cross-validates a **Ridge Regression Site Suitability Model** (5-Fold CV **R² = 0.543**, **RMSE = 6.527**) and a **Random Forest Hourly Footfall Forecaster** (chronological hold-out **R² = 0.876**, **RMSE = 5.299**, **MAE = 3.780**).
- Delivers **Exact Linear SHAP** decision explainability and an interactive **Leaflet.js + Chart.js Executive Dashboard** with a real-time **"What-If" Store Placement Simulator**.

---

## 2. Problem Statement & Business Objectives

1. **Distinguishing Transit Crowds from Engaged Shoppers:** Raw headcount fails to measure commercial intent.
2. **Preventing Store Cannibalization:** Opening a new branch too close to an existing outlet splits existing revenue rather than capturing incremental demand.
3. **Dynamic Staffing & Inventory Alignment:** Without hourly demand forecasting, stores overstaff during afternoon lulls and understaff during evening/weekend peaks.
4. **Transparent Executive Decision Support:** Stakeholders require explainable drivers behind every location score rather than black-box predictions.

---

## 3. System Architecture & Data Pipeline

1. **Data Contracts (`src/data/schemas.py`):** Pydantic v2 models (`POISchema`, `FootfallPingSchema`, `StoreMetricSchema`) enforcing coordinate bounds, dwell limits, and conversion ratios.
2. **Ingestion (`src/data/osm_loader.py`, `src/data/mobility_generator.py`):** Overpass API POI extraction with curated Bengaluru/Pune fallback + probabilistic diurnal/bimodal mobility generator.
3. **Cleaning & Storage (`src/data/cleaner.py`):** Deduplication, bounding-box clipping, dwell anomaly filtering (`0.5–720 min`), temporal slot enrichment, and **Apache Parquet** columnar export (`100%` completeness/retention).
4. **Geospatial Engineering (`src/features/spatial_grid.py`, `src/features/catchment.py`):** Geodesic Haversine distance, Resolution-9 hexagonal binning, distance-decay catchment radii (mean Primary `52.1m`, Secondary `75.4m`), and pairwise cannibalization detection (`2` overlapping pairs).
5. **KPI Feature Engineering (`src/features/mobility_metrics.py`):** 12+ engineered retail KPIs compiled into `retail_features_master.parquet` (`15 POIs × 31 features`).

---

## 4. Key Exploratory & Geospatial Findings

| Metric | Observed Value | Business Implication |
|---|---|---|
| **Total Telemetry Records** | `6,636` pings (`450` devices) | Statistically robust 14-day corridor sample |
| **Mean / Median Dwell Time** | `14.99` min / `5.25` min | Strong right-skew (`1.51`), confirming bimodal behavior |
| **Engaged Shopper Ratio (DPI)** | `37.4%` (`2,479` shoppers) | Storefront merchandising must convert the `62.6%` passersby |
| **Peak Hour & Trough Ratio** | `19:00` (`77.75×` over `03:00`) | Peak retail staffing required `18:00–21:00` |
| **Weekend Uplift Multiplier** | `1.41×` (`598.2` vs `424.3`/day) | Weekend shift expansion yields highest marginal capture |
| **Top Ranked Site** | Blue Tokai Koramangala (`69.3/100`) | Highest footfall (`468`), strong DPI (`0.372`), low volatility |

---

## 5. Machine Learning & Explainability Results

### 5.1 Retail Site Suitability Model (5-Fold Cross-Validation)
| Candidate Model | CV RMSE | CV MAE | CV R² | Selection |
|---|---:|---:|---:|---|
| **RidgeBaseline** | **6.527** | **5.232** | **0.543** | **Selected Winner** |
| RandomForest | 9.262 | 8.107 | 0.080 | Overfits small tabular N=15 |
| GradientBoosting | 9.432 | 8.635 | 0.046 | Overfits small tabular N=15 |

**Top Global SHAP Drivers (`Exact Linear SHAP`, Base Value = `48.727`):**
1. `catchment_efficiency` (Mean |SHAP| = `3.571` pts)
2. `dpi` — Dwell-to-Passerby Index (`3.228` pts)
3. `total_pings` (`2.471` pts)
4. `repeat_visitor_ratio` (`2.423` pts)
5. `weekend_uplift_ratio` (`2.073` pts)

### 5.2 Hourly Footfall Forecaster (Chronological 234h Train / 78h Hold-Out Test)
| Candidate Model | Test RMSE | Test MAE | Test R² | Test MAPE | Selection |
|---|---:|---:|---:|---:|---|
| RidgeBaseline | 6.072 | 4.807 | 0.837 | 58.8% | Baseline |
| **RandomForest** | **5.299** | **3.780** | **0.876** | **32.4%** | **Selected Winner** |
| GradientBoosting | 5.455 | 4.069 | 0.868 | 34.5% | Runner-up |

**Top Permutation Importance Signals:** `lag_24h` (`8.537 ± 1.189`), `lag_1h` (`1.833 ± 0.333`), `sin_hour` (`1.570 ± 0.381`), `cos_hour` (`1.184 ± 0.123`).

---

## 6. Actionable Business Recommendations

1. **Prioritize High-DPI, Compact Catchments:** Target corridors with `catchment_efficiency > 0.025` and `DPI > 38%` (e.g., Koramangala 4th Block & Indiranagar 12th Main) rather than raw transit intersections.
2. **Deploy Evening & Weekend Surge Rosters:** Scale store staffing by `+40%` between `17:30` and `21:30`, particularly Friday–Sunday, aligned with the `1.41×` weekend uplift.
3. **Mandate Pre-Lease Simulator Audits:** Require every proposed lease to pass the GeoPulse **What-If Simulator** with `cannibalization_risk != High` and predicted suitability `≥ 55/100` prior to CapEx approval.
