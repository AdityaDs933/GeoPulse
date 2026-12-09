# GeoPulse Cloud & Container Deployment Guide

GeoPulse is packaged as a single unified service: **FastAPI** serves both the REST intelligence endpoints (`/api/*`) and the interactive **Leaflet + Chart.js** dashboard (`/`).

---

## Option 1: Deploy to Render (Recommended Free Tier)

1. Push your repository to GitHub (`AdityaDs933/GeoPulse`).
2. Log in to [Render](https://render.com) → **New** → **Blueprint**.
3. Connect the `GeoPulse` repository; Render automatically detects [`render.yaml`](../render.yaml).
4. Click **Apply** — Render will install dependencies, run `run_multicity_pipeline.py` & `export_sql_views.py`, and verify `/api/health`.

---

## Option 2: Run with Docker

```bash
# Build container image
docker build -t geopulse:latest .

# Run container on port 8000
docker run -p 8000:8000 -e GEOPULSE_ENV=production geopulse:latest
```

Then open:
- Dashboard: `http://localhost:8000/`
- Swagger API Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/health`

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `PORT` | `8000` | HTTP port bound by Uvicorn |
| `GEOPULSE_ENV` | `development` | Runtime environment label (`development` / `production`) |
| `ALLOWED_ORIGINS` | `*` | Comma-separated CORS allowed origins |
