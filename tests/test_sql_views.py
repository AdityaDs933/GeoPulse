"""
Unit tests for SQLite Analytical Views Exporter (Week 3).
"""

import sqlite3
from scripts.export_sql_views import build_sql_database


def test_build_sql_database(tmp_path):
    db_file = tmp_path / "test_geopulse.db"
    out = build_sql_database(db_file)
    assert out.exists()

    conn = sqlite3.connect(str(out))
    try:
        rows = conn.execute("SELECT COUNT(*) FROM v_store_suitability_leaderboard").fetchone()[0]
        assert rows >= 25  # 15 Bengaluru + 12 Pune POIs

        cats = conn.execute("SELECT COUNT(*) FROM v_category_benchmark_by_city").fetchone()[0]
        assert cats >= 8

        hotspots = conn.execute("SELECT COUNT(*) FROM v_top_hex_hotspots").fetchone()[0]
        assert hotspots >= 6
    finally:
        conn.close()
