"""
Performance & SLA Tests for GeoPulse FastAPI Endpoints (Week 4 · Day 2).
"""

from scripts.benchmark_api import run_benchmark


def test_api_latency_sla_under_100ms():
    """Verify all core API endpoints meet <100ms P95 latency SLA."""
    report = run_benchmark(iterations=30, save_report=False)
    assert report["overall_sla_status"] == "PASS"
    for ep in report["endpoints"]:
        assert ep["p95_ms"] < 100.0, f"{ep['endpoint']} exceeded 100ms P95: {ep['p95_ms']}ms"
        assert ep["throughput_rps"] > 10.0
