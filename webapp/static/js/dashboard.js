/* Dashboard charts drawn with Chart.js from /api/dashboard-data. */
(function () {
  "use strict";

  const BLUE = "#284a40";
  const BLUE_LIGHT = "#f4a276";
  const GREY = "#8a94a0";

  const naira = (v) => {
    const abs = Math.abs(v);
    if (abs >= 1e9) return "₦" + (v / 1e9).toFixed(1) + "B";
    if (abs >= 1e6) return "₦" + (v / 1e6).toFixed(0) + "M";
    if (abs >= 1e3) return "₦" + (v / 1e3).toFixed(0) + "K";
    return "₦" + v.toFixed(0);
  };
  const nairaFull = (v) => "₦" + Math.round(v).toLocaleString("en-NG");

  const LABELS = {
    size_sqm: "Size (sqm)", location: "Location", year_built: "Year built",
    bathrooms: "Bathrooms", property_type: "Property type", bedrooms: "Bedrooms",
    furnished: "Furnished", parking_spaces: "Parking spaces", has_pool: "Swimming pool",
    has_security: "24h security",
  };

  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.color = "#5c6670";
  Chart.defaults.plugins.legend.display = false;
  Chart.defaults.maintainAspectRatio = false;

  function barChart(id, labels, values, opts) {
    const el = document.getElementById(id);
    if (!el) return;
    new Chart(el, {
      type: "bar",
      data: { labels, datasets: [{ data: values, backgroundColor: opts.colors || BLUE, borderRadius: 4, maxBarThickness: 28 }] },
      options: {
        indexAxis: opts.horizontal ? "y" : "x",
        scales: {
          [opts.horizontal ? "x" : "y"]: { ticks: { callback: opts.tick }, grid: { color: "#eef1f5" }, ...(opts.valueScale || {}) },
          [opts.horizontal ? "y" : "x"]: { grid: { display: false } },
        },
        plugins: { tooltip: { callbacks: { label: (ctx) => opts.tooltip(ctx.parsed[opts.horizontal ? "x" : "y"]) } } },
      },
    });
  }

  function scatter(id, points) {
    const el = document.getElementById(id);
    if (!el || !points.length) return;
    const all = points.flatMap((p) => [p.x, p.y]);
    const lo = Math.min(...all), hi = Math.max(...all);
    new Chart(el, {
      type: "scatter",
      data: {
        datasets: [
          { label: "Test property", data: points, backgroundColor: "rgba(31,95,191,.45)", pointRadius: 3 },
          { label: "Perfect prediction", type: "line", data: [{ x: lo, y: lo }, { x: hi, y: hi }], borderColor: GREY, borderDash: [6, 4], borderWidth: 1.5, pointRadius: 0 },
        ],
      },
      options: {
        plugins: {
          legend: { display: true, position: "bottom", labels: { boxWidth: 12 } },
          tooltip: { callbacks: { label: (ctx) => `Actual ${nairaFull(ctx.parsed.x)}, predicted ${nairaFull(ctx.parsed.y)}` } },
        },
        scales: {
          x: { type: "logarithmic", title: { display: true, text: "Actual price" }, ticks: { callback: naira, maxTicksLimit: 6 }, grid: { color: "#eef1f5" } },
          y: { type: "logarithmic", title: { display: true, text: "Predicted price" }, ticks: { callback: naira, maxTicksLimit: 6 }, grid: { color: "#eef1f5" } },
        },
      },
    });
  }

  const root = document.getElementById("dashboard");
  if (!root) return;

  fetch(root.dataset.source)
    .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .then((d) => {
      barChart("chartLocation", d.price_by_location.labels, d.price_by_location.values,
        { horizontal: true, tick: naira, tooltip: (v) => "Median " + nairaFull(v) });
      barChart("chartType", d.price_by_type.labels, d.price_by_type.values,
        { horizontal: false, tick: naira, tooltip: (v) => "Median " + nairaFull(v) });

      const imp = Object.entries(d.feature_importances);
      barChart("chartImportance", imp.map(([k]) => LABELS[k] || k), imp.map(([, v]) => +(v * 100).toFixed(1)),
        { horizontal: true, tick: (v) => v + "%", tooltip: (v) => v.toFixed(1) + "% of importance" });

      const names = Object.keys(d.comparison);
      const r2 = names.map((n) => +d.comparison[n].r2.toFixed(3));
      const best = r2.indexOf(Math.max(...r2));
      barChart("chartComparison", names, r2,
        { horizontal: false, tick: (v) => v.toFixed(2), tooltip: (v) => "R² " + v.toFixed(3),
          colors: r2.map((_, i) => (i === best ? BLUE : BLUE_LIGHT)),
          valueScale: { min: Math.max(0, Math.floor((Math.min(...r2) - 0.05) * 20) / 20), max: 1 } });

      scatter("chartScatter", d.actual_vs_predicted);
    })
    .catch((err) => {
      const box = document.getElementById("chartError");
      if (box) { box.textContent = "Charts could not be loaded: " + err.message; box.classList.remove("d-none"); }
    });
})();
