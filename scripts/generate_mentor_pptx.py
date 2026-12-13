"""
Generate Executive Mentor Review PowerPoint Presentation (.pptx) for GeoPulse.
Covers Week 1 & Week 2 completed work, live dashboard walkthrough,
ML/SHAP evaluation results, and the Week 3 & Week 4 implementation roadmap.
"""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

ROOT_DIR = Path(__file__).resolve().parent.parent
FIGURES_DIR = ROOT_DIR / "reports" / "figures"
OUT_PATH = ROOT_DIR / "reports" / "GeoPulse_Mentor_Review_Presentation.pptx"

# Corporate Palette
NAVY = RGBColor(15, 23, 42)       # #0F172A
SKY = RGBColor(2, 132, 199)       # #0284C7
TEAL = RGBColor(13, 148, 136)     # #0D9488
SLATE = RGBColor(71, 85, 105)     # #475569
LIGHT_BG = RGBColor(241, 245, 249)# #F1F5F9
WHITE = RGBColor(255, 255, 255)
AMBER = RGBColor(217, 119, 6)     # #D97706


def add_header(slide, title_text: str, subtitle_text: str = ""):
    """Add a clean corporate top bar and slide title."""
    # Accent bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = SKY
    bar.line.fill.background()

    # Title
    tx = slide.shapes.add_textbox(Inches(0.6), Inches(0.28), Inches(12.1), Inches(0.6))
    tf = tx.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title_text
    p.font.name = "Calibri"
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = NAVY

    if subtitle_text:
        p2 = tf.add_paragraph()
        p2.text = subtitle_text
        p2.font.name = "Calibri"
        p2.font.size = Pt(13)
        p2.font.color.rgb = SLATE


def add_footer(slide, slide_num: int):
    """Add consistent footer."""
    tx = slide.shapes.add_textbox(Inches(0.6), Inches(7.05), Inches(12.1), Inches(0.3))
    tf = tx.text_frame
    p = tf.paragraphs[0]
    p.text = f"GeoPulse: Hyper-Local Retail Mobility Analytics  |  Infotact Solutions (Ref: ITS/DA/1825)  |  Slide {slide_num}"
    p.font.name = "Calibri"
    p.font.size = Pt(10)
    p.font.color.rgb = SLATE


def add_card(slide, left, top, width, height, title: str, bullets: list[str], accent_color=SKY):
    """Add a styled content card with colored left accent."""
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.fill.solid()
    card.fill.fore_color.rgb = LIGHT_BG
    card.line.color.rgb = RGBColor(203, 213, 225)
    card.line.width = Pt(1)

    # Top accent strip
    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.08))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent_color
    strip.line.fill.background()

    tx = slide.shapes.add_textbox(Inches(left + 0.2), Inches(top + 0.18), Inches(width - 0.4), Inches(height - 0.28))
    tf = tx.text_frame
    tf.word_wrap = True

    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.name = "Calibri"
    p0.font.size = Pt(15)
    p0.font.bold = True
    p0.font.color.rgb = NAVY
    p0.space_after = Pt(6)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"• {b}"
        p.font.name = "Calibri"
        p.font.size = Pt(12)
        p.font.color.rgb = SLATE
        p.space_after = Pt(4)


def build_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # ── SLIDE 1: Title Slide ───────────────────────────────────────────
    s1 = prs.slides.add_slide(blank_layout)
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()

    accent = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.8), Inches(0.14), Inches(3.2))
    accent.fill.solid()
    accent.fill.fore_color.rgb = TEAL
    accent.line.fill.background()

    tx = s1.shapes.add_textbox(Inches(1.2), Inches(1.8), Inches(11.0), Inches(3.6))
    tf = tx.text_frame
    tf.word_wrap = True

    p = tf.paragraphs[0]
    p.text = "INFOTACT SOLUTIONS · FINAL INTERNSHIP PROJECT PRESENTATION"
    p.font.name = "Calibri"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = RGBColor(56, 189, 248)
    p.space_after = Pt(12)

    p2 = tf.add_paragraph()
    p2.text = "GeoPulse: Hyper-Local Retail Mobility Analytics"
    p2.font.name = "Calibri"
    p2.font.size = Pt(40)
    p2.font.bold = True
    p2.font.color.rgb = WHITE
    p2.space_after = Pt(14)

    p3 = tf.add_paragraph()
    p3.text = "End-to-End Geospatial Intelligence, Predictive ML/SHAP, FastAPI Platform & Multi-City Demo"
    p3.font.name = "Calibri"
    p3.font.size = Pt(18)
    p3.font.color.rgb = RGBColor(203, 213, 225)
    p3.space_after = Pt(28)

    p4 = tf.add_paragraph()
    p4.text = "Presenter: Aditya Singh  |  Role: Data Associate L1 Intern  |  Ref: ITS/DA/1825"
    p4.font.name = "Calibri"
    p4.font.size = Pt(14)
    p4.font.color.rgb = RGBColor(148, 163, 184)

    # ── SLIDE 2: Business Problem & Objectives ─────────────────────────
    s2 = prs.slides.add_slide(blank_layout)
    add_header(s2, "1. Business Problem & Why GeoPulse Matters", "Replacing subjective 'gut-feeling' store selection with spatial & mobility intelligence")
    add_card(s2, 0.6, 1.4, 3.85, 5.2, "The Traditional Retail Trap", [
        "Commercial leases lock in ₹50L–₹2Cr CapEx for 5+ years.",
        "Transit Illusion: High street crowd often means commuters, not buyers.",
        "Cannibalization: Opening near an existing branch splits own revenue.",
        "Static Staffing: Fixed shifts miss evening & weekend demand spikes.",
    ], AMBER)
    add_card(s2, 4.75, 1.4, 3.85, 5.2, "How GeoPulse Solves It", [
        "Separates passersby (<15m) from engaged shoppers (≥15m) via DPI.",
        "Models Primary, Secondary & Tertiary catchments to flag overlap risk.",
        "Predicts hourly footfall demand (R² = 0.876) for dynamic shift planning.",
        "Explains every site score (0–100) using Exact Linear SHAP values.",
    ], TEAL)
    add_card(s2, 8.9, 1.4, 3.85, 5.2, "Bengaluru Corridor Scope", [
        "Focus: Koramangala & Indiranagar retail belts.",
        "15 Retail POIs across 5 categories (Cafe, Apparel, Restaurant, Supermarket, Electronics).",
        "6,636 mobility pings across 450 unique devices over 14 days.",
        "39/39 automated Pytest checks passing with GitHub Actions CI.",
    ], SKY)
    add_footer(s2, 2)

    # ── SLIDE 3: Week 1 Completed (Data & Spatial Engineering) ─────────
    s3 = prs.slides.add_slide(blank_layout)
    add_header(s3, "2. Week 1 Completed: Data Pipeline & Geospatial Engineering", "Days 1–6 transformed raw coordinates into a 31-feature retail intelligence matrix")
    add_card(s3, 0.6, 1.4, 5.9, 2.5, "Days 1–3: Architecture, Ingestion & Parquet", [
        "Modular Python architecture (src/, config/, data/, tests/, reports/).",
        "Strict Pydantic v2 data contracts (POISchema, FootfallPingSchema).",
        "OpenStreetMap POI loader + realistic diurnal/bimodal telemetry generator.",
        "Automated cleaning, anomaly filtering & Apache Parquet export (100% retention).",
    ], SKY)
    add_card(s3, 6.8, 1.4, 5.9, 2.5, "Days 4–6: EDA, Hex-Binning & 12 Retail KPIs", [
        "Mapped 6,636 pings into 22 Resolution-9 hexagonal spatial cells (~174m).",
        "Computed 45 concentric catchment polygons (Primary 52.1m, Secondary 75.4m).",
        "Flagged 2 overlapping store pairs for cannibalization risk monitoring.",
        "Engineered 12 KPIs (DPI, FVI, Weekend Uplift, Catchment Efficiency) → 15×31 matrix.",
    ], TEAL)
    add_card(s3, 0.6, 4.2, 12.1, 2.4, "Top-Ranked Sites from Master Feature Matrix (Week 1 Output)", [
        "#1 Blue Tokai Coffee Roasters Koramangala — Score: 69.3/100 | Footfall: 468 pings | DPI: 37.2% | Low Volatility",
        "#2 Reliance Digital Indiranagar — Score: 58.8/100 | Footfall: 441 pings | Highest DPI: 41.0%",
        "#3 H&M Koramangala — Score: 57.5/100 | Footfall: 428 pings | DPI: 40.9% | Strong Weekend Uplift (1.70x)",
    ], NAVY)
    add_footer(s3, 3)

    # ── SLIDE 4: EDA Visual Insights ───────────────────────────────────
    s4 = prs.slides.add_slide(blank_layout)
    add_header(s4, "3. Exploratory Data Analysis: Key Mobility Discoveries", "Bimodal dwell separation and 1.41x weekend surge validated across 6,636 pings")
    fig1 = FIGURES_DIR / "01_diurnal_footfall_curve.png"
    fig2 = FIGURES_DIR / "02_dwell_time_bimodal_distribution.png"
    if fig1.exists():
        s4.shapes.add_picture(str(fig1), Inches(0.55), Inches(1.4), width=Inches(6.0))
    if fig2.exists():
        s4.shapes.add_picture(str(fig2), Inches(6.75), Inches(1.4), width=Inches(6.0))
    add_card(s4, 0.6, 5.0, 12.1, 1.7, "Actionable Takeaways for Retail Mentors", [
        "Peak Hour (19:00) generates 77.75x more traffic than 03:00 trough; Weekend daily volume is 1.41x higher than Weekdays.",
        "62.6% of pedestrians are rapid passersby (<15m, median 5.25m); 37.4% are high-intent shoppers (≥15m) — proving raw headcount is misleading.",
    ], TEAL)
    add_footer(s4, 4)

    # ── SLIDE 5: Week 2 ML & SHAP Explainability ───────────────────────
    s5 = prs.slides.add_slide(blank_layout)
    add_header(s5, "4. Week 2 Completed: ML Models & Exact Linear SHAP", "Site Suitability (Ridge R²=0.543) & Hourly Footfall Forecaster (RandomForest R²=0.876)")
    fig5 = FIGURES_DIR / "05_suitability_shap_drivers.png"
    fig6 = FIGURES_DIR / "06_footfall_forecast_evaluation.png"
    if fig5.exists():
        s5.shapes.add_picture(str(fig5), Inches(0.55), Inches(1.4), width=Inches(6.05))
    if fig6.exists():
        s5.shapes.add_picture(str(fig6), Inches(6.75), Inches(1.4), width=Inches(6.05))
    add_card(s5, 0.6, 4.95, 12.1, 1.75, "Model Evaluation & Explainability Summary", [
        "Site Suitability (5-Fold CV): RidgeBaseline (RMSE=6.53, R²=0.543) beat tree ensembles by avoiding overfitting on N=15 POIs.",
        "Top SHAP Drivers: catchment_efficiency (3.57 pts), DPI (3.23 pts), total_pings (2.47 pts), repeat_visitor_ratio (2.42 pts).",
        "Footfall Forecaster (78h Hold-Out): RandomForest achieved R²=0.876, MAE=3.78 pings/hr; lag_24h is the #1 predictive signal.",
    ], SKY)
    add_footer(s5, 5)

    # ── SLIDE 6: Live Dashboard Walkthrough ────────────────────────────
    s6 = prs.slides.add_slide(blank_layout)
    add_header(s6, "5. Live Dashboard: How Much Works Right Now", "Fully interactive frontend (index.html) powered by real Bengaluru analytical outputs")
    add_card(s6, 0.6, 1.4, 5.9, 2.55, "Live KPIs & Interactive Leaflet Map", [
        "4 Live KPI Cards: Total Footfall (6,636), Top Site (Blue Tokai 69.3), Peak Hour (19:00 / 1.41x), Shopper DPI (37.4%).",
        "Toggleable Map Layers: Retail POIs, Resolution-9 Hex Density Cells, and 45 Catchment Polygons.",
        "Category Filter Pills: Instant filtering across Cafe, Apparel, Restaurant, Supermarket, and Electronics.",
    ], SKY)
    add_card(s6, 6.8, 1.4, 5.9, 2.55, "Dynamic Charts & Clickable Leaderboard", [
        "3 Chart.js Visuals: Diurnal Trajectory, ML Hold-Out Forecast (Actual vs Predicted), and Global SHAP Drivers.",
        "Interactive Site Leaderboard: Ranked table of all 15 POIs with DPI, Volatility (FVI), and Primary SHAP Driver.",
        "Click-to-Inspect: Clicking any table row pans/zooms the map directly to that store and opens its SHAP popup.",
    ], TEAL)
    add_card(s6, 0.6, 4.25, 12.1, 2.4, "Zero-CORS Architecture & Export Readiness", [
        "scripts/export_dashboard_data.py compiles Parquet, GeoJSON, and Model JSONs into dashboard_data.js + dashboard_data.json.",
        "Works both via local HTTP server (http://localhost:8000) and offline file:// preview without backend setup friction.",
        "1-Click 'Export Executive Summary' button downloads structured JSON for leadership reporting.",
    ], NAVY)
    add_footer(s6, 6)

    # ── SLIDE 7: What-If Simulator & Engineering Quality ───────────────
    s7 = prs.slides.add_slide(blank_layout)
    add_header(s7, "6. 'What-If' Store Simulator & CI/CD Engineering Rigor", "Real-time decision support system + 39/39 automated Pytest suite")
    add_card(s7, 0.6, 1.4, 6.2, 5.2, "How the What-If Simulator Works", [
        "User clicks 'Enable Drop Pin' and clicks anywhere on the Bengaluru map (or picks a corridor preset).",
        "Selects proposed store category and catchment radius (150m–500m).",
        "Client-side spatial engine computes Haversine proximity to nearby hex cells and existing POIs.",
        "Runs live Ridge model inference using exported scaler & coefficients to output Suitability Score (0–100).",
        "Reports Estimated Weekly Visitors, Engaged Shoppers, Direct Competitors, and Cannibalization Risk.",
        "1-Click 'Export Location Dossier (JSON)' downloads the complete site evaluation.",
    ], TEAL)
    add_card(s7, 7.1, 1.4, 5.6, 5.2, "Production Software Standards", [
        "39 / 39 Pytest unit & integration tests passing across 8 test modules.",
        "GitHub Actions CI (.github/workflows/ci.yml) runs the full pipeline + pytest on every push.",
        "All deliverables documented: Final Project Report, Presentation Deck, Hinglish Deep-Dive PDF, and README.",
        "Clean Git history with conventional commits pushed to AdityaDs933/GeoPulse.",
    ], SKY)
    add_footer(s7, 7)

    # ── SLIDE 8: Week 3 Completed ──────────────────────────────────────
    s8 = prs.slides.add_slide(blank_layout)
    add_header(s8, "7. Week 3 Completed: FastAPI Backend, Multi-City & SQL BI", "Scaled GeoPulse into a multi-city REST service with curated SQLite BI views")
    add_card(s8, 0.6, 1.4, 3.85, 5.2, "1. FastAPI REST Backend", [
        "Built FastAPI + Uvicorn service (src/api/main.py) with Swagger UI (/docs).",
        "Endpoints: /api/health, /api/cities, /api/dashboard/{city}, /api/simulate, /api/benchmark.",
        "Added @lru_cache in-memory payload caching for sub-5ms responses.",
    ], SKY)
    add_card(s8, 4.75, 1.4, 3.85, 5.2, "2. Pune Multi-City Expansion", [
        "Activated Pune (FC Road & Koregaon Park): 12 POIs, 5,287 pings, 23 hex cells.",
        "Pune Suitability Ridge R² = 0.881 | GradientBoosting Forecaster R² = 0.800.",
        "Added topbar City Switcher & Cross-City Benchmark cards in index.html.",
    ], TEAL)
    add_card(s8, 8.9, 1.4, 3.85, 5.2, "3. SQLite & Power BI Views", [
        "Built geopulse_analytics.db via scripts/export_sql_views.py.",
        "3 curated SQL views: v_store_suitability_leaderboard, v_category_benchmark_by_city, v_top_hex_hotspots.",
        "Ready for direct Power BI / DBeaver executive reporting.",
    ], AMBER)
    add_footer(s8, 8)

    # ── SLIDE 9: Week 4 Completed ──────────────────────────────────────
    s9 = prs.slides.add_slide(blank_layout)
    add_header(s9, "8. Week 4 Completed: Cloud Packaging, SLA & Final Report", "Containerized deployment, <12ms API P95 latency, and publication PDF report")
    add_card(s9, 0.6, 1.4, 5.9, 5.2, "Cloud Packaging & API SLA Benchmarks", [
        "Packaged with Dockerfile, .dockerignore, render.yaml, Procfile & docs/DEPLOYMENT.md.",
        "100-iteration SLA Benchmark PASS: /api/simulate P95 = 3.82ms (338.7 req/s).",
        "/api/dashboard/bengaluru P95 = 5.10ms | /api/dashboard/pune P95 = 11.20ms.",
    ], SKY)
    add_card(s9, 6.8, 1.4, 5.9, 5.2, "Final Infotact Deliverables Package", [
        "Generated publication-grade GeoPulse_Final_Project_Report.pdf with embedded charts.",
        "49/49 Pytest unit & integration tests passing with GitHub Actions CI/CD.",
        "Live interactive multi-city dashboard + What-If Simulator ready for demonstration.",
    ], TEAL)
    add_footer(s9, 9)

    # ── SLIDE 10: Summary & Q&A ────────────────────────────────────────
    s10 = prs.slides.add_slide(blank_layout)
    add_header(s10, "9. Final Summary & Infotact Deliverables Sign-Off", "100% of assigned Data Associate L1 project deliverables complete")
    add_card(s10, 0.6, 1.5, 12.1, 4.9, "Complete Deliverables Checklist (Ref: ITS/DA/1825)", [
        "Source Code & CI/CD: Modular Python pipeline + FastAPI + Interactive Dashboard (49/49 tests passing).",
        "Model Evaluation Results: Cross-validated Ridge, RandomForest & GradientBoosting + Exact Linear SHAP.",
        "Project Reports & Docs: Final PDF Report, 10-Slide PPTX Deck, Hinglish Deep-Dive PDF, Deployment Guide & README.",
        "Live Demonstration: Multi-city Bengaluru & Pune explorer, Cross-City Benchmark & What-If Store Simulator.",
    ], TEAL)
    add_footer(s10, 10)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PATH))
    print(f"Successfully generated PPTX at: {OUT_PATH}")


if __name__ == "__main__":
    build_presentation()
