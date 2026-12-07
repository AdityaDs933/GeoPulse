# GeoPulse: Hyper-Local Retail Mobility Analytics
## Executive Presentation Deck (10-Slide Structure)

---

### Slide 1: Title & Internship Context
- **Title:** GeoPulse — Hyper-Local Retail Mobility Analytics
- **Subtitle:** Turning Urban Footfall Telemetry into Explainable Retail Site Selection
- **Presenter:** Aditya Singh | Data Associate L1 Intern, Infotact Solutions (`ITS/DA/1825`)
- **Corridor Focus:** Bengaluru (Koramangala & Indiranagar)

---

### Slide 2: The Business Problem — Why "Gut Feeling" Fails
- Retail store leases lock in **₹50L – ₹2Cr CapEx** for 5+ years.
- **Trap #1 (Transit Illusion):** Busy streets often have high commuter pass-through, not shoppers.
- **Trap #2 (Cannibalization):** Opening too close to an existing outlet splits existing revenue.
- **Trap #3 (Static Staffing):** Fixed shifts miss the `1.41×` weekend and `19:00` evening surges.

---

### Slide 3: Solution Architecture (End-to-End Pipeline)
- **Ingestion & Contracts:** OpenStreetMap POIs + Mobility Telemetry validated via **Pydantic v2**.
- **Storage & Cleaning:** Deduplication, dwell anomaly filtering, **Apache Parquet** columnar storage.
- **Geospatial Engine:** Resolution-9 **Hexagonal Spatial Binning** (`22` cells) + **Catchment Polygons** (`45` zones).
- **ML & XAI:** **Ridge Suitability Scorer**, **Random Forest Forecaster**, and **Exact Linear SHAP**.
- **Decision UI:** Interactive **Leaflet.js + Chart.js** dashboard with **What-If Simulator**.

---

### Slide 4: Exploratory Data Analysis — Key Mobility Insights
- **6,636** cleaned pings across **450** unique devices & **15** retail POIs.
- **Bimodal Dwell Split:** `62.6%` Passersby (`<15m`) vs. `37.4%` Engaged Shoppers (`≥15m`).
- **Peak Window:** `19:00` (`77.75×` trough), with **1.41×** higher daily traffic on weekends.
- *(Visuals: `01_diurnal_footfall_curve.png`, `02_dwell_time_bimodal_distribution.png`)*

---

### Slide 5: Geospatial Hex-Binning & Catchment Modeling
- Replaced distorted square grids with **equidistant hexagonal cells** (Res 9, ~174m).
- Computed **Primary (60%, 52.1m)**, **Secondary (85%, 75.4m)**, and **Tertiary (100%)** trade areas.
- Automated **Cannibalization Overlap** detection flagged **2 overlapping pairs**.

---

### Slide 6: 12 Engineered Retail KPIs
- **Dwell-to-Passerby Index (DPI):** Separates genuine buyers from sidewalk traffic.
- **Footfall Volatility Index (FVI):** Measures daily demand stability for inventory planning.
- **Catchment Efficiency:** Footfall density per square meter of trade area.
- **Top Ranked Store:** *Blue Tokai Coffee Roasters Koramangala* (`69.3 / 100`).

---

### Slide 7: Machine Learning — Suitability & Footfall Forecasting
- **Suitability Scoring (5-Fold CV):** `RidgeBaseline` (`R² = 0.543`, `RMSE = 6.53`) outperformed tree ensembles on compact N=15 tabular data.
- **Hourly Footfall Forecaster (78h Hold-Out):** `RandomForest` achieved **`R² = 0.876`**, **`MAE = 3.78` pings/hr**.
- *(Visual: `06_footfall_forecast_evaluation.png`)*

---

### Slide 8: Explainable AI (SHAP) — Opening the Black Box
- **Exact Linear SHAP** proves *why* a location scores high (`base + Σφ = prediction`).
- Top Drivers: `catchment_efficiency` (`3.57` pts), `dpi` (`3.23` pts), `total_pings` (`2.47` pts).
- Permutation Importance confirms `lag_24h` is the #1 forecasting signal.
- *(Visual: `05_suitability_shap_drivers.png`)*

---

### Slide 9: Live Demo — Interactive Dashboard & What-If Simulator
- Filterable Leaflet corridor map (POIs, Hex Hotspots, Catchment Polygons).
- **What-If Drop-Pin Simulator:** Click anywhere on the map to predict suitability, weekly visitors, competitor count, and cannibalization risk—with 1-click JSON Dossier export.

---

### Slide 10: Business Impact, Engineering Rigor & Next Steps
- **Engineering Quality:** Modular `src/` package, full `pytest` suite, and **GitHub Actions CI/CD**.
- **Business ROI:** Reduces pre-lease site selection risk, prevents cannibalization, and aligns staffing to peak hours.
- **Future Scope:** Live telecom/SDK mobility feeds and multi-city expansion (Pune, Mumbai, Delhi NCR).
