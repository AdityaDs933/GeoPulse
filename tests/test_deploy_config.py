"""
Unit tests for Week 4 Day 1: Cloud Deployment Configuration & Environment Settings.
"""

from pathlib import Path
from fastapi.testclient import TestClient

from src.config import ROOT_DIR
from src.api.main import app

client = TestClient(app)


def test_deployment_files_exist():
    """Verify Docker, Render, and Procfile deployment artifacts exist and are configured."""
    dockerfile = ROOT_DIR / "Dockerfile"
    dockerignore = ROOT_DIR / ".dockerignore"
    render_yaml = ROOT_DIR / "render.yaml"
    procfile = ROOT_DIR / "Procfile"
    deploy_doc = ROOT_DIR / "docs" / "DEPLOYMENT.md"

    for p in [dockerfile, dockerignore, render_yaml, procfile, deploy_doc]:
        assert p.exists(), f"Missing deployment artifact: {p}"

    df_text = dockerfile.read_text(encoding="utf-8")
    assert "uvicorn src.api.main:app" in df_text
    assert "HEALTHCHECK" in df_text

    ry_text = render_yaml.read_text(encoding="utf-8")
    assert "healthCheckPath: /api/health" in ry_text
    assert "uvicorn src.api.main:app" in ry_text


def test_health_includes_version_and_environment():
    """Verify /api/health exposes version and environment for cloud probes."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["version"] == "2.0.0"
    assert "environment" in data
