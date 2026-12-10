"""
API Latency & Throughput Benchmark Script for GeoPulse (Week 4 · Day 2).
Measures Min, Mean, P50, P95, P99, and Max response times across core FastAPI
endpoints and validates against the <100ms P95 SLA target.
"""

from datetime import datetime
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
from fastapi.testclient import TestClient

from src.config import ROOT_DIR
from src.api.main import app


def _measure_endpoint(client: TestClient, method: str, url: str, iterations: int, json_body: Dict[str, Any] = None) -> Dict[str, Any]:
    """Execute an endpoint `iterations` times and compute latency statistics (ms)."""
    # Warm-up request
    if method == "GET":
        client.get(url)
    else:
        client.post(url, json=json_body)

    latencies_ms: List[float] = []
    t_total_start = time.perf_counter()

    for _ in range(iterations):
        t0 = time.perf_counter()
        if method == "GET":
            resp = client.get(url)
        else:
            resp = client.post(url, json=json_body)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert resp.status_code == 200, f"{method} {url} failed with {resp.status_code}"
        latencies_ms.append(elapsed_ms)

    total_sec = time.perf_counter() - t_total_start
    arr = np.array(latencies_ms)

    return {
        "endpoint": f"{method} {url}",
        "iterations": iterations,
        "min_ms": round(float(np.min(arr)), 3),
        "mean_ms": round(float(np.mean(arr)), 3),
        "p50_ms": round(float(np.percentile(arr, 50)), 3),
        "p95_ms": round(float(np.percentile(arr, 95)), 3),
        "p99_ms": round(float(np.percentile(arr, 99)), 3),
        "max_ms": round(float(np.max(arr)), 3),
        "throughput_rps": round(iterations / max(1e-6, total_sec), 1),
        "sla_pass_under_100ms": bool(np.percentile(arr, 95) < 100.0),
    }


def run_benchmark(iterations: int = 100, save_report: bool = True) -> Dict[str, Any]:
    """Run latency benchmarks across all core GeoPulse API endpoints."""
    client = TestClient(app)

    benchmarks = [
        _measure_endpoint(client, "GET", "/api/health", iterations),
        _measure_endpoint(client, "GET", "/api/dashboard/bengaluru", iterations),
        _measure_endpoint(client, "GET", "/api/dashboard/pune", iterations),
        _measure_endpoint(
            client,
            "POST",
            "/api/simulate",
            iterations,
            json_body={
                "city_key": "bengaluru",
                "category": "cafe",
                "latitude": 12.9360,
                "longitude": 77.6245,
                "radius_m": 300,
            },
        ),
    ]

    all_pass = all(b["sla_pass_under_100ms"] for b in benchmarks)
    report = {
        "project": "GeoPulse",
        "generated_at": datetime.now().isoformat(),
        "sla_target_p95_ms": 100.0,
        "overall_sla_status": "PASS" if all_pass else "FAIL",
        "endpoints": benchmarks,
    }

    if save_report:
        out_path = ROOT_DIR / "reports" / "api_latency_benchmark.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    print("=" * 64)
    print("GeoPulse Week 4 · Day 2: FastAPI Latency & SLA Benchmark")
    print("=" * 64)
    rep = run_benchmark(iterations=100, save_report=True)
    for b in rep["endpoints"]:
        status = "PASS" if b["sla_pass_under_100ms"] else "FAIL"
        print(
            f"  [{status}] {b['endpoint']:30s} | P50: {b['p50_ms']:6.2f}ms | "
            f"P95: {b['p95_ms']:6.2f}ms | {b['throughput_rps']:7.1f} req/s"
        )
    print(f"\nOverall SLA (<100ms P95): {rep['overall_sla_status']}")
    print("Saved report: reports/api_latency_benchmark.json")
