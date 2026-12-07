// GeoPulse Interactive Retail Mobility & What-If Simulator (Days 9 & 10)

const CATEGORY_COLORS = {
  cafe: "#0284c7",
  apparel: "#7c3aed",
  restaurant: "#d97706",
  supermarket: "#059669",
  electronics: "#dc2626",
};

function haversineMeters(lat1, lon1, lat2, lon2) {
  const R = 6371000;
  const toRad = (d) => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

document.addEventListener("DOMContentLoaded", () => {
  const DATA = window.GEOPULSE_DATA;
  if (!DATA) {
    console.error("GEOPULSE_DATA not found. Run scripts/export_dashboard_data.py first.");
    return;
  }

  // 1. Populate KPIs
  document.getElementById("kpi-footfall").textContent = DATA.kpis.total_footfall.toLocaleString();
  document.getElementById("kpi-devices").textContent = `${DATA.metadata.distinct_devices} distinct devices · ${DATA.metadata.observation_days} days`;
  document.getElementById("kpi-top-site").textContent = DATA.kpis.top_site_name;
  document.getElementById("kpi-top-score").textContent = `ML Suitability Score: ${DATA.kpis.top_site_score} / 100`;
  document.getElementById("kpi-peak").textContent = DATA.kpis.peak_hour;
  document.getElementById("kpi-uplift").textContent = `Weekend uplift: ${DATA.kpis.weekend_uplift}x over weekday`;
  document.getElementById("kpi-dpi").textContent = `${DATA.kpis.shopper_dpi_pct}%`;
  document.getElementById("kpi-dwell").textContent = `Mean dwell: ${DATA.kpis.mean_dwell_minutes} mins (≥15m threshold)`;

  // 2. Initialize Leaflet Map centered on Bengaluru
  const map = L.map("activity-map", { scrollWheelZoom: true }).setView(
    DATA.metadata.center,
    DATA.metadata.zoom
  );

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map);

  const poiLayer = L.layerGroup().addTo(map);
  const hexLayer = L.layerGroup().addTo(map);
  const catchmentLayer = L.layerGroup();
  const simLayer = L.layerGroup().addTo(map);

  const markersByPoi = {};
  let activeCategory = "all";

  function renderMapLayers() {
    poiLayer.clearLayers();
    hexLayer.clearLayers();
    catchmentLayer.clearLayers();

    // Hex Cells
    DATA.hex_cells.forEach((cell) => {
      const radius = 90 + (cell.total_pings / 950) * 110;
      L.circle([cell.lat, cell.lon], {
        radius,
        color: "#0d9488",
        fillColor: "#0d9488",
        fillOpacity: 0.12 + (cell.density_rank / 100) * 0.25,
        weight: 1,
      })
        .bindPopup(
          `<strong>Hex Cell ${cell.hex_id}</strong><br>` +
            `Footfall: ${cell.total_pings} pings<br>` +
            `Shopper Ratio: ${(cell.shopper_ratio * 100).toFixed(1)}%<br>` +
            `Density Percentile: ${cell.density_rank}th`
        )
        .addTo(hexLayer);
    });

    // Catchment GeoJSON
    if (DATA.catchment_geojson) {
      L.geoJSON(DATA.catchment_geojson, {
        filter: (feat) =>
          activeCategory === "all" || feat.properties.category === activeCategory,
        style: (feat) => ({
          color: feat.properties.color,
          fillColor: feat.properties.color,
          fillOpacity: feat.properties.opacity,
          weight: 1.2,
        }),
      }).addTo(catchmentLayer);
    }

    // POI Markers
    const filteredPois = DATA.pois.filter(
      (p) => activeCategory === "all" || p.category === activeCategory
    );

    filteredPois.forEach((poi) => {
      const color = CATEGORY_COLORS[poi.category] || "#0284c7";
      const topDriver = poi.top_drivers && poi.top_drivers[0]
        ? `${poi.top_drivers[0].feature} (${poi.top_drivers[0].contribution >= 0 ? "+" : ""}${poi.top_drivers[0].contribution})`
        : "N/A";

      const marker = L.circleMarker([poi.latitude, poi.longitude], {
        radius: 8,
        color: "#ffffff",
        weight: 2,
        fillColor: color,
        fillOpacity: 0.95,
      })
        .bindPopup(
          `<div style="min-width:200px">` +
            `<strong>${poi.name}</strong><br>` +
            `<span style="color:#64748b;text-transform:capitalize">${poi.category} · ${poi.brand}</span><hr style="margin:6px 0;border:0;border-top:1px solid #e2e8f0">` +
            `<b>Suitability Score:</b> ${poi.suitability_score} / 100<br>` +
            `<b>Footfall:</b> ${poi.total_pings} pings<br>` +
            `<b>Shopper DPI:</b> ${(poi.dpi * 100).toFixed(1)}%<br>` +
            `<b>Mean Dwell:</b> ${poi.mean_dwell_minutes} mins<br>` +
            `<b>Top SHAP Driver:</b> ${topDriver}` +
          `</div>`
        )
        .addTo(poiLayer);

      markersByPoi[poi.poi_id] = marker;
    });
  }

  // Layer toggles
  document.getElementById("toggle-pois").addEventListener("change", (e) => {
    e.target.checked ? map.addLayer(poiLayer) : map.removeLayer(poiLayer);
  });
  document.getElementById("toggle-hex").addEventListener("change", (e) => {
    e.target.checked ? map.addLayer(hexLayer) : map.removeLayer(hexLayer);
  });
  document.getElementById("toggle-catchments").addEventListener("change", (e) => {
    e.target.checked ? map.addLayer(catchmentLayer) : map.removeLayer(catchmentLayer);
  });

  // Category filter pills
  document.querySelectorAll(".filter-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".filter-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeCategory = btn.dataset.category;
      renderMapLayers();
      renderLeaderboard();
    });
  });

  // 3. Leaderboard Table
  function renderLeaderboard() {
    const tbody = document.getElementById("leaderboard-body");
    tbody.innerHTML = "";
    const filtered = DATA.pois.filter(
      (p) => activeCategory === "all" || p.category === activeCategory
    );

    filtered.forEach((poi, idx) => {
      const tr = document.createElement("tr");
      const topDrv = poi.top_drivers && poi.top_drivers[0]
        ? `${poi.top_drivers[0].feature} (${poi.top_drivers[0].contribution >= 0 ? "+" : ""}${poi.top_drivers[0].contribution})`
        : "--";

      tr.innerHTML = `
        <td><strong>#${idx + 1}</strong></td>
        <td><strong>${poi.name}</strong></td>
        <td><span class="badge">${poi.category}</span></td>
        <td>${poi.total_pings.toLocaleString()}</td>
        <td>${(poi.dpi * 100).toFixed(1)}%</td>
        <td>${poi.mean_dwell_minutes}m</td>
        <td>${poi.footfall_volatility_index.toFixed(3)}</td>
        <td><span class="score-pill">${poi.suitability_score}</span></td>
        <td><code>${topDrv}</code></td>
      `;
      tr.addEventListener("click", () => {
        map.setView([poi.latitude, poi.longitude], 15, { animate: true });
        if (markersByPoi[poi.poi_id]) {
          markersByPoi[poi.poi_id].openPopup();
        }
      });
      tbody.appendChild(tr);
    });
  }

  renderMapLayers();
  renderLeaderboard();

  // 4. Charts (Chart.js)
  if (window.Chart) {
    // Diurnal Curve
    new Chart(document.getElementById("diurnal-chart"), {
      type: "line",
      data: {
        labels: DATA.diurnal_curve.hours,
        datasets: [
          {
            label: "Weekend (Avg/hr)",
            data: DATA.diurnal_curve.weekend_avg,
            borderColor: "#0284c7",
            backgroundColor: "rgba(2, 132, 199, 0.12)",
            fill: true,
            tension: 0.35,
          },
          {
            label: "Weekday (Avg/hr)",
            data: DATA.diurnal_curve.weekday_avg,
            borderColor: "#64748b",
            borderDash: [5, 5],
            tension: 0.35,
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false },
    });

    // Forecast Actual vs Predicted
    const fc = DATA.forecast_series;
    document.getElementById("forecast-sub").textContent =
      `${fc.model_name} · R² = ${fc.metrics.r2} · MAE = ${fc.metrics.mae} pings/hr`;

    new Chart(document.getElementById("forecast-chart"), {
      type: "line",
      data: {
        labels: fc.timestamps,
        datasets: [
          {
            label: "Actual Footfall",
            data: fc.actual,
            borderColor: "#0f172a",
            borderWidth: 2,
            pointRadius: 0,
          },
          {
            label: `Predicted (${fc.model_name})`,
            data: fc.predicted,
            borderColor: "#0d9488",
            borderDash: [4, 4],
            borderWidth: 2,
            pointRadius: 0,
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false },
    });

    // SHAP Drivers
    const topShap = DATA.shap_global.slice(0, 7);
    new Chart(document.getElementById("shap-chart"), {
      type: "bar",
      data: {
        labels: topShap.map((d) => d.feature),
        datasets: [
          {
            label: "Mean |SHAP| Impact (Pts)",
            data: topShap.map((d) => d.mean_abs_shap),
            backgroundColor: "#0284c7",
            borderRadius: 4,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
      },
    });
  }

  // 5. Day 10: What-If Retail Site Simulator
  let simActive = false;
  let lastDossier = null;
  const simBtn = document.getElementById("toggle-sim-btn");
  const mapEl = document.getElementById("activity-map");
  const radiusInput = document.getElementById("sim-radius");
  const radiusVal = document.getElementById("sim-radius-val");
  const categorySelect = document.getElementById("sim-category");
  const exportDossierBtn = document.getElementById("export-dossier-btn");

  radiusInput.addEventListener("input", () => {
    radiusVal.textContent = `${radiusInput.value}m`;
    if (lastDossier) {
      runSimulation(lastDossier.latitude, lastDossier.longitude);
    }
  });

  categorySelect.addEventListener("change", () => {
    if (lastDossier) {
      runSimulation(lastDossier.latitude, lastDossier.longitude);
    }
  });

  simBtn.addEventListener("click", () => {
    simActive = !simActive;
    simBtn.classList.toggle("active", simActive);
    simBtn.textContent = simActive ? "Drop Pin Active (Click Map)" : "Enable Drop Pin";
    mapEl.classList.toggle("sim-cursor", simActive);
  });

  function runSimulation(lat, lon) {
    const radiusM = Number(radiusInput.value);
    const category = categorySelect.value;

    simLayer.clearLayers();
    L.circle([lat, lon], {
      radius: radiusM,
      color: "#dc2626",
      fillColor: "#dc2626",
      fillOpacity: 0.14,
      weight: 2,
      dashArray: "6 4",
    }).addTo(simLayer);

    L.marker([lat, lon])
      .bindPopup(`<strong>Simulated ${category.toUpperCase()} Site</strong><br>Radius: ${radiusM}m`)
      .addTo(simLayer)
      .openPopup();

    // Spatial aggregation from nearby hex cells & POIs
    let estFootfall14d = 0;
    let weightedDpiSum = 0;
    let weightTotal = 0;

    DATA.hex_cells.forEach((cell) => {
      const d = haversineMeters(lat, lon, cell.lat, cell.lon);
      if (d <= radiusM * 1.5) {
        const w = 1 / Math.max(50, d);
        estFootfall14d += cell.total_pings * Math.exp(-d / (radiusM * 0.9));
        weightedDpiSum += cell.shopper_ratio * w;
        weightTotal += w;
      }
    });

    // Baseline fallback if dropped in sparse zone
    const weeklyVisitors = Math.max(120, Math.round((estFootfall14d / 2) * 1.0));
    const avgDpi = weightTotal > 0 ? weightedDpiSum / weightTotal : 0.35;
    const engagedShoppers = Math.round(weeklyVisitors * avgDpi);

    // Count nearby competitors
    let sameCatComp = 0;
    let allNearby = 0;
    DATA.pois.forEach((poi) => {
      const d = haversineMeters(lat, lon, poi.latitude, poi.longitude);
      if (d <= radiusM) {
        allNearby += 1;
        if (poi.category === category) sameCatComp += 1;
      }
    });

    const riskLevel = sameCatComp >= 2 ? "High" : sameCatComp === 1 ? "Moderate" : "Low";

    // Client-side Ridge inference using exported model parameters
    const m = DATA.simulator_model;
    const featureVector = {
      total_pings: Math.min(600, Math.max(200, weeklyVisitors * 1.1)),
      dpi: avgDpi,
      mean_dwell_minutes: 15.0 + (avgDpi - 0.37) * 20,
      footfall_volatility_index: 0.23,
      weekend_uplift_ratio: 1.41,
      peak_hour_concentration: 0.33,
      evening_dominance_score: 0.40,
      same_category_competitors: sameCatComp,
      competitor_density_score: allNearby > 0 ? sameCatComp / allNearby : 0.0,
      catchment_efficiency: (weeklyVisitors * 2) / (Math.PI * (radiusM * 0.3) ** 2),
      repeat_visitor_ratio: 0.44,
      primary_radius_m: radiusM * 0.25,
      rating: 4.4,
    };

    let rawScore = m.intercept;
    m.feature_names.forEach((fname, i) => {
      const val = featureVector[fname] ?? 0;
      const z = (val - m.scaler_mean[i]) / (m.scaler_scale[i] || 1);
      rawScore += m.coef[i] * z;
    });
    const predictedScore = Math.max(0, Math.min(100, rawScore)).toFixed(1);

    // Update Simulator UI
    document.getElementById("sim-score").textContent = predictedScore;
    document.getElementById("sim-weekly").textContent = weeklyVisitors.toLocaleString();
    document.getElementById("sim-shoppers").textContent = `${engagedShoppers.toLocaleString()} (${(avgDpi * 100).toFixed(1)}%)`;
    document.getElementById("sim-competitors").textContent = `${sameCatComp} (${allNearby} total nearby)`;
    document.getElementById("sim-risk").textContent = riskLevel;
    document.getElementById("sim-coords").textContent = `Simulated Pin: ${lat.toFixed(5)}, ${lon.toFixed(5)} · Radius ${radiusM}m`;

    lastDossier = {
      generated_at: new Date().toISOString(),
      proposed_category: category,
      latitude: Number(lat.toFixed(6)),
      longitude: Number(lon.toFixed(6)),
      catchment_radius_m: radiusM,
      predicted_suitability_score: Number(predictedScore),
      estimated_weekly_visitors: weeklyVisitors,
      estimated_engaged_shoppers: engagedShoppers,
      estimated_dpi: Number(avgDpi.toFixed(3)),
      same_category_competitors: sameCatComp,
      cannibalization_risk: riskLevel,
      model_used: m.model_name,
    };
    exportDossierBtn.disabled = false;
  }

  map.on("click", (e) => {
    if (!simActive) return;
    runSimulation(e.latlng.lat, e.latlng.lng);
  });

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const lat = Number(btn.dataset.lat);
      const lon = Number(btn.dataset.lon);
      map.setView([lat, lon], 15, { animate: true });
      runSimulation(lat, lon);
    });
  });

  exportDossierBtn.addEventListener("click", () => {
    if (!lastDossier) return;
    const blob = new Blob([JSON.stringify(lastDossier, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `geopulse-site-dossier-${lastDossier.proposed_category}.json`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  document.getElementById("export-executive-btn").addEventListener("click", () => {
    const summary = {
      project: "GeoPulse Hyper-Local Retail Mobility Analytics",
      corridor: DATA.metadata.city,
      kpis: DATA.kpis,
      top_3_sites: DATA.pois.slice(0, 3).map((p) => ({
        name: p.name,
        category: p.category,
        suitability_score: p.suitability_score,
        dpi: p.dpi,
        total_pings: p.total_pings,
      })),
      forecast_performance: DATA.forecast_series.metrics,
    };
    const blob = new Blob([JSON.stringify(summary, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "geopulse-executive-summary.json";
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
});
