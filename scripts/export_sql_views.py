"""
SQL Analytical Views Exporter for GeoPulse (Week 3).
Loads processed Bengaluru & Pune datasets into a queryable SQLite analytical
database (data/processed/geopulse_analytics.db) with curated SQL views ready
for Power BI, Tableau, or direct SQL querying.
"""

import json
import sqlite3
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from src.config import ROOT_DIR

DB_PATH = ROOT_DIR / "data" / "processed" / "geopulse_analytics.db"
CITIES_DIR = ROOT_DIR / "data" / "processed" / "cities"


def build_sql_database(db_path: Path = DB_PATH) -> Path:
    """Populate SQLite database with multi-city retail & mobility tables and views."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    poi_frames: List[pd.DataFrame] = []
    hex_frames: List[pd.DataFrame] = []
    hourly_frames: List[pd.DataFrame] = []

    for city_key in ["bengaluru", "pune"]:
        json_file = CITIES_DIR / f"{city_key}_dashboard.json"
        if not json_file.exists():
            continue
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        df_p = pd.DataFrame(data["pois"]).drop(columns=["top_drivers"], errors="ignore")
        df_p["city_key"] = city_key
        poi_frames.append(df_p)

        df_h = pd.DataFrame(data["hex_cells"])
        df_h["city_key"] = city_key
        hex_frames.append(df_h)

        diurnal = data["diurnal_curve"]
        df_d = pd.DataFrame({
            "city_key": city_key,
            "hour": diurnal["hours"],
            "weekday_avg_pings": diurnal["weekday_avg"],
            "weekend_avg_pings": diurnal["weekend_avg"],
        })
        hourly_frames.append(df_d)

    conn = sqlite3.connect(str(db_path))
    try:
        if poi_frames:
            pd.concat(poi_frames, ignore_index=True).to_sql("dim_retail_pois", conn, index=False, if_exists="replace")
        if hex_frames:
            pd.concat(hex_frames, ignore_index=True).to_sql("fact_hex_density", conn, index=False, if_exists="replace")
        if hourly_frames:
            pd.concat(hourly_frames, ignore_index=True).to_sql("fact_diurnal_curves", conn, index=False, if_exists="replace")

        # Create curated SQL views for BI / Power BI consumption
        conn.executescript("""
            CREATE VIEW IF NOT EXISTS v_store_suitability_leaderboard AS
            SELECT
                city_key,
                poi_id,
                name,
                category,
                brand,
                total_pings,
                ROUND(dpi * 100, 1) AS shopper_dpi_pct,
                mean_dwell_minutes,
                footfall_volatility_index,
                suitability_score
            FROM dim_retail_pois
            ORDER BY city_key, suitability_score DESC;

            CREATE VIEW IF NOT EXISTS v_category_benchmark_by_city AS
            SELECT
                city_key,
                category,
                COUNT(*) AS store_count,
                SUM(total_pings) AS total_footfall,
                ROUND(AVG(dpi) * 100, 1) AS avg_dpi_pct,
                ROUND(AVG(suitability_score), 1) AS avg_suitability_score
            FROM dim_retail_pois
            GROUP BY city_key, category
            ORDER BY city_key, avg_suitability_score DESC;

            CREATE VIEW IF NOT EXISTS v_top_hex_hotspots AS
            SELECT
                city_key,
                hex_id,
                lat,
                lon,
                total_pings,
                ROUND(shopper_ratio * 100, 1) AS shopper_pct,
                density_rank
            FROM fact_hex_density
            WHERE density_rank >= 75.0
            ORDER BY city_key, total_pings DESC;
        """)
        conn.commit()
    finally:
        conn.close()

    print(f"Built SQLite analytical database with BI views at: {db_path}")
    return db_path


if __name__ == "__main__":
    build_sql_database()
