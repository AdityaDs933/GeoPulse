// GeoPulse Multi-City Retail Mobility & FastAPI What-If Simulator (Week 3)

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
  const CITIES_FALLBACK = window.GEOPULSE_CITIES || { bengaluru: window.GEOPULSE_DATA };
  let currentCityKey = "bengaluru";
  let DATA = CITIES_FALLBACK[currentCityKey];

  if (!DATA) {
    console.error("No GeoPulse city data found. Run scripts/run_multicity_pipeline.py first.");
    return;
  }

  // Leaflet Map Initialization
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

  let markersByPoi = {};
  let activeCategory = "all";
  let searchQuery = "";
  let diurnalChart = null;
  let forecastChart = null;
  let shapChart = null;
  let simActive = false;
  let lastDossier = null;

  function getFilteredPois() {
    const q = searchQuery.trim().toLowerCase();
    return DATA.pois.filter((p) => {
      const catMatch = activeCategory === "all" || p.category === activeCategory;
      const textMatch =
        !q ||
        p.name.toLowerCase().includes(q) ||
        p.brand.toLowerCase().includes(q) ||
        p.category.toLowerCase().includes(q);
      return catMatch && textMatch;
    });
  }

  function renderShapInspector(poi) {
    if (!poi) return;
    document.getElementById("inspector-subtitle").textContent = `${poi.name} · ${poi.category.toUpperCase()}`;
    document.getElementById("inspector-score").textContent = `${poi.suitability_score} / 100`;

    document.getElementById("inspector-meta").innerHTML = `
      <div><span>Brand &amp; Rating</span><strong>${poi.brand} (★ ${poi.rating})</strong></div>
      <div><span>Shopper DPI</span><strong>${(poi.dpi * 100).toFixed(1)}% (${poi.engaged_shoppers} shoppers)</strong></div>
      <div><span>Catchment Radii</span><strong>${poi.primary_radius_m}m / ${poi.secondary_radius_m}m</strong></div>
      <div><span>Direct Competitors</span><strong>${poi.same_category_competitors} within 300m</strong></div>
    `;

    const barsEl = document.getElementById("inspector-shap-bars");
    const drivers = poi.top_drivers || [];
    const maxAbs = Math.max(1, ...drivers.map((d) => Math.abs(d.contribution)));
    barsEl.innerHTML = drivers
      .map((d) => {
        const pct = Math.min(100, Math.round((Math.abs(d.contribution) / maxAbs) * 100));
        const sign = d.contribution >= 0 ? "+" : "";
        const cls = d.contribution >= 0 ? "pos" : "neg";
        return `
          <div class="shap-bar-row">
            <div class="shap-bar-label">
              <span>${d.feature}</span>
              <span>${sign}${d.contribution} pts</span>
            </div>
            <div class="shap-bar-track">
              <div class="shap-bar-fill ${cls}" style="width: ${pct}%"></div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  function renderKPIs() {
    document.getElementById("meta-eyebrow").textContent =
      `${DATA.metadata.city.toUpperCase()} · ${DATA.metadata.observation_days}-DAY WINDOW`;
    document.getElementById("sidebar-city").textContent = DATA.metadata.city;
    document.getElementById("kpi-footfall").textContent = DATA.kpis.total_footfall.toLocaleString();
    document.getElementById("kpi-devices").textContent =
      `${DATA.metadata.distinct_devices} distinct devices · ${DATA.metadata.observation_days} days`;
    document.getElementById("kpi-top-site").textContent = DATA.kpis.top_site_name;
    document.getElementById("kpi-top-score").textContent =
      `ML Suitability Score: ${DATA.kpis.top_site_score} / 100`;
    document.getElementById("kpi-peak").textContent = DATA.kpis.peak_hour;
    document.getElementById("kpi-uplift").textContent =
      `Weekend uplift: ${DATA.kpis.weekend_uplift}x over weekday`;
    document.getElementById("kpi-dpi").textContent = `${DATA.kpis.shopper_dpi_pct}%`;
    document.getElementById("kpi-dwell").textContent =
      `Mean dwell: ${DATA.kpis.mean_dwell_minutes} mins (≥15m threshold)`;
  }

  function renderMapLayers() {
    poiLayer.clearLayers();
    hexLayer.clearLayers();
    catchmentLayer.clearLayers();
    markersByPoi = {};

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

    const filteredPois = getFilteredPois();

    filteredPois.forEach((poi) => {
      const color = CATEGORY_COLORS[poi.category] || "#0284c7";
      const topDriver =
        poi.top_drivers && poi.top_drivers[0]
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
        .on("click", () => renderShapInspector(poi))
        .addTo(poiLayer);

      markersByPoi[poi.poi_id] = marker;
    });
  }

  function renderLeaderboard() {
    const tbody = document.getElementById("leaderboard-body");
    tbody.innerHTML = "";
    const filtered = getFilteredPois();

    filtered.forEach((poi, idx) => {
      const tr = document.createElement("tr");
      const topDrv =
        poi.top_drivers && poi.top_drivers[0]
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
        renderShapInspector(poi);
      });
      tbody.appendChild(tr);
    });
  }

  function renderCharts() {
    if (!window.Chart) return;
    if (diurnalChart) diurnalChart.destroy();
    if (forecastChart) forecastChart.destroy();
    if (shapChart) shapChart.destroy();

    diurnalChart = new Chart(document.getElementById("diurnal-chart"), {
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

    const fc = DATA.forecast_series;
    document.getElementById("forecast-sub").textContent =
      `${fc.model_name} · R² = ${fc.metrics.r2} · MAE = ${fc.metrics.mae} pings/hr`;

    forecastChart = new Chart(document.getElementById("forecast-chart"), {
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

    const topShap = DATA.shap_global.slice(0, 7);
    shapChart = new Chart(document.getElementById("shap-chart"), {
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

  function renderPresets() {
    const container = document.querySelector(".preset-row");
    const presets = DATA.metadata.presets || [];
    container.innerHTML = "<span>Quick Presets:</span>";
    presets.forEach((p) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset-btn";
      btn.textContent = p.label;
      btn.addEventListener("click", () => {
        map.setView([p.lat, p.lon], 15, { animate: true });
        runSimulation(p.lat, p.lon);
      });
      container.appendChild(btn);
    });
  }

  async function renderBenchmark() {
    const grid = document.getElementById("benchmark-grid");
    if (!grid) return;

    let cities = [];
    try {
      const resp = await fetch("/api/benchmark");
      if (resp.ok) {
        const json = await resp.json();
        cities = json.cities || [];
      }
    } catch {
      // Fallback to local bundle
    }

    if (cities.length === 0) {
      cities = Object.entries(CITIES_FALLBACK).map(([key, d]) => ({
        city_key: key,
        city_name: d.metadata.city,
        total_pois: d.metadata.total_pois,
        total_footfall: d.kpis.total_footfall,
        shopper_dpi_pct: d.kpis.shopper_dpi_pct,
        mean_dwell_minutes: d.kpis.mean_dwell_minutes,
        peak_hour: d.kpis.peak_hour,
        weekend_uplift: d.kpis.weekend_uplift,
        top_site_name: d.kpis.top_site_name,
        top_site_score: d.kpis.top_site_score,
        forecast_model: d.forecast_series.model_name,
        forecast_r2: d.forecast_series.metrics.r2,
      }));
    }

    grid.innerHTML = "";
    cities.forEach((c) => {
      const isCurrent = c.city_key === currentCityKey;
      const card = document.createElement("div");
      card.className = `bench-card${isCurrent ? " active-city" : ""}`;
      card.innerHTML = `
        <div class="bench-head">
          <h3>${c.city_name}</h3>
          <button type="button" class="btn ${isCurrent ? "btn-primary" : "btn-outline"} bench-switch-btn" ${isCurrent ? "disabled" : ""}>
            ${isCurrent ? "Active View" : "Switch to City"}
          </button>
        </div>
        <div class="bench-stats">
          <div><span>Footfall / POIs</span><strong>${c.total_footfall.toLocaleString()} / ${c.total_pois}</strong></div>
          <div><span>Shopper DPI</span><strong>${c.shopper_dpi_pct}% (${c.mean_dwell_minutes}m)</strong></div>
          <div><span>Weekend Uplift</span><strong>${c.weekend_uplift}x (${c.peak_hour})</strong></div>
          <div><span>Top Site</span><strong>${c.top_site_name.split(" ")[0]} (${c.top_site_score})</strong></div>
          <div><span>Forecast Model</span><strong>${c.forecast_model}</strong></div>
          <div><span>Hold-Out R²</span><strong>${c.forecast_r2}</strong></div>
        </div>
      `;
      const btn = card.querySelector(".bench-switch-btn");
      if (!isCurrent) {
        btn.addEventListener("click", () => {
          const select = document.getElementById("city-select");
          select.value = c.city_key;
          select.dispatchEvent(new Event("change"));
        });
      }
      grid.appendChild(card);
    });
  }

  function refreshAllViews() {
    simLayer.clearLayers();
    lastDossier = null;
    document.getElementById("export-dossier-btn").disabled = true;
    document.getElementById("sim-score").textContent = "--";
    document.getElementById("sim-weekly").textContent = "--";
    document.getElementById("sim-shoppers").textContent = "--";
    document.getElementById("sim-competitors").textContent = "--";
    document.getElementById("sim-risk").textContent = "--";
    document.getElementById("sim-coords").textContent = 'Click "Enable Drop Pin" or choose a preset above.';

    map.setView(DATA.metadata.center, DATA.metadata.zoom);
    renderKPIs();
    renderMapLayers();
    renderLeaderboard();
    renderShapInspector(DATA.pois[0]);
    renderCharts();
    renderPresets();
    renderBenchmark();
    renderStaffingPlanner();
  }

  async function renderStaffingPlanner() {
    const summaryEl = document.getElementById("planner-summary");
    const stripEl = document.getElementById("planner-strip");
    if (!summaryEl || !stripEl) return;

    const isWeekend = document.getElementById("planner-day-type").value === "weekend";
    const baseStaff = Math.max(1, Math.min(50, Number(document.getElementById("planner-base-staff").value) || 4));

    let plan;
    try {
      const resp = await fetch("/api/forecast/next24h", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ city_key: currentCityKey, is_weekend: isWeekend, base_staff: baseStaff }),
      });
      if (resp.ok) {
        plan = await resp.json();
      } else {
        throw new Error("Forecast API unavailable");
      }
    } catch {
      const hours = DATA.diurnal_curve.hours;
      const series = isWeekend ? DATA.diurnal_curve.weekend_avg : DATA.diurnal_curve.weekday_avg;
      const maxVal = Math.max(...series, 1);
      const schedule = hours.map((h, i) => {
        const val = series[i];
        const r = val / maxVal;
        const tier = r >= 0.7 ? "Peak Surge" : r >= 0.35 ? "Moderate" : "Off-Peak";
        const staff = r >= 0.7 ? Math.ceil(baseStaff * 1.5) : r >= 0.35 ? baseStaff : Math.max(1, Math.floor(baseStaff * 0.5));
        return { hour: h, predicted_pings: val, demand_tier: tier, recommended_staff: staff };
      });
      const peakIdx = series.indexOf(Math.max(...series));
      plan = {
        day_type: isWeekend ? "Weekend" : "Weekday",
        total_predicted_pings: Number(series.reduce((a, b) => a + b, 0).toFixed(1)),
        peak_hour: hours[peakIdx],
        peak_staff_required: Math.max(...schedule.map((s) => s.recommended_staff)),
        schedule,
      };
    }

    summaryEl.innerHTML = `
      <div><span>Day Profile:</span> <strong>${plan.day_type}</strong></div>
      <div><span>Predicted 24h Traffic:</span> <strong>${plan.total_predicted_pings} pings</strong></div>
      <div><span>Peak Surge Hour:</span> <strong>${plan.peak_hour}</strong></div>
      <div><span>Peak Staff Needed:</span> <strong>${plan.peak_staff_required} associates</strong></div>
    `;

    stripEl.innerHTML = plan.schedule
      .map((s) => {
        const cls = s.demand_tier === "Peak Surge" ? "tier-peak" : s.demand_tier === "Moderate" ? "tier-mod" : "";
        return `
          <div class="planner-slot ${cls}" title="${s.demand_tier}: ${s.predicted_pings} pings">
            <span>${s.hour}</span>
            <strong>${s.recommended_staff} staff</strong>
            <span>${s.predicted_pings}p</span>
          </div>
        `;
      })
      .join("");
  }

  document.getElementById("planner-day-type")?.addEventListener("change", renderStaffingPlanner);
  document.getElementById("planner-base-staff")?.addEventListener("input", renderStaffingPlanner);

  // 1-Click Leaderboard CSV Export
  document.getElementById("export-csv-btn")?.addEventListener("click", () => {
    const rows = getFilteredPois();
    const headers = ["Rank", "POI_ID", "Name", "Category", "Brand", "Footfall", "DPI", "Mean_Dwell_Min", "Volatility_FVI", "Suitability_Score"];
    const csvLines = [headers.join(",")];
    rows.forEach((p, idx) => {
      const safeName = `"${String(p.name).replace(/"/g, '""')}"`;
      csvLines.push([
        idx + 1, p.poi_id, safeName, p.category, `"${p.brand}"`,
        p.total_pings, p.dpi, p.mean_dwell_minutes, p.footfall_volatility_index, p.suitability_score
      ].join(","));
    });
    const blob = new Blob([csvLines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `geopulse-leaderboard-${currentCityKey}.csv`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  // Live Store Search
  const searchInput = document.getElementById("poi-search");
  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      searchQuery = e.target.value;
      renderMapLayers();
      renderLeaderboard();
    });
  }

  // Dark / Light Theme Toggle
  const themeBtn = document.getElementById("theme-toggle-btn");
  if (themeBtn) {
    const savedTheme = localStorage.getItem("geopulse_theme");
    if (savedTheme === "dark") {
      document.body.classList.add("dark-theme");
      themeBtn.textContent = "☀️ Light";
    }
    themeBtn.addEventListener("click", () => {
      const isDark = document.body.classList.toggle("dark-theme");
      themeBtn.textContent = isDark ? "☀️ Light" : "🌙 Dark";
      localStorage.setItem("geopulse_theme", isDark ? "dark" : "light");
    });
  }

  // City Switcher (FastAPI /api/dashboard/{city} with offline fallback)
  document.getElementById("city-select").addEventListener("change", async (e) => {
    currentCityKey = e.target.value;
    try {
      const resp = await fetch(`/api/dashboard/${currentCityKey}`);
      if (resp.ok) {
        DATA = await resp.json();
        document.getElementById("api-status-badge").innerHTML = '<span class="pulse"></span> FASTAPI LIVE';
      } else {
        throw new Error("API unavailable");
      }
    } catch {
      DATA = CITIES_FALLBACK[currentCityKey] || DATA;
      document.getElementById("api-status-badge").innerHTML = '<span class="pulse"></span> LOCAL BUNDLE';
    }
    refreshAllViews();
  });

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

  // What-If Simulator
  const simBtn = document.getElementById("toggle-sim-btn");
  const mapEl = document.getElementById("activity-map");
  const radiusInput = document.getElementById("sim-radius");
  const radiusVal = document.getElementById("sim-radius-val");
  const categorySelect = document.getElementById("sim-category");
  const exportDossierBtn = document.getElementById("export-dossier-btn");

  radiusInput.addEventListener("input", () => {
    radiusVal.textContent = `${radiusInput.value}m`;
    if (lastDossier) runSimulation(lastDossier.latitude, lastDossier.longitude);
  });

  categorySelect.addEventListener("change", () => {
    if (lastDossier) runSimulation(lastDossier.latitude, lastDossier.longitude);
  });

  simBtn.addEventListener("click", () => {
    simActive = !simActive;
    simBtn.classList.toggle("active", simActive);
    simBtn.textContent = simActive ? "Drop Pin Active (Click Map)" : "Enable Drop Pin";
    mapEl.classList.toggle("sim-cursor", simActive);
  });

  function clientSideSimulation(lat, lon, category, radiusM) {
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

    const weeklyVisitors = Math.max(120, Math.round(estFootfall14d / 2));
    const avgDpi = weightTotal > 0 ? weightedDpiSum / weightTotal : 0.35;
    const engagedShoppers = Math.round(weeklyVisitors * avgDpi);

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

    return {
      city_key: currentCityKey,
      proposed_category: category,
      latitude: Number(lat.toFixed(6)),
      longitude: Number(lon.toFixed(6)),
      catchment_radius_m: radiusM,
      predicted_suitability_score: Number(Math.max(0, Math.min(100, rawScore)).toFixed(1)),
      estimated_weekly_visitors: weeklyVisitors,
      estimated_engaged_shoppers: engagedShoppers,
      estimated_dpi: Number(avgDpi.toFixed(3)),
      same_category_competitors: sameCatComp,
      all_nearby_stores: allNearby,
      cannibalization_risk: riskLevel,
      model_used: m.model_name,
    };
  }

  async function runSimulation(lat, lon) {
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

    let res;
    try {
      const resp = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          city_key: currentCityKey,
          category,
          latitude: lat,
          longitude: lon,
          radius_m: radiusM,
        }),
      });
      if (resp.ok) {
        res = await resp.json();
      } else {
        throw new Error("Simulate API failed");
      }
    } catch {
      res = clientSideSimulation(lat, lon, category, radiusM);
    }

    document.getElementById("sim-score").textContent = res.predicted_suitability_score;
    document.getElementById("sim-weekly").textContent = res.estimated_weekly_visitors.toLocaleString();
    document.getElementById("sim-shoppers").textContent =
      `${res.estimated_engaged_shoppers.toLocaleString()} (${(res.estimated_dpi * 100).toFixed(1)}%)`;
    document.getElementById("sim-competitors").textContent =
      `${res.same_category_competitors} (${res.all_nearby_stores} total nearby)`;
    document.getElementById("sim-risk").textContent = res.cannibalization_risk;
    document.getElementById("sim-coords").textContent =
      `Simulated Pin: ${res.latitude}, ${res.longitude} · Radius ${res.catchment_radius_m}m`;

    lastDossier = { generated_at: new Date().toISOString(), ...res };
    exportDossierBtn.disabled = false;
  }

  map.on("click", (e) => {
    if (!simActive) return;
    runSimulation(e.latlng.lat, e.latlng.lng);
  });

  exportDossierBtn.addEventListener("click", () => {
    if (!lastDossier) return;
    const blob = new Blob([JSON.stringify(lastDossier, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `geopulse-site-dossier-${lastDossier.city_key}-${lastDossier.proposed_category}.json`;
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
    a.download = `geopulse-executive-summary-${currentCityKey}.json`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  // Initial render
  refreshAllViews();
});
