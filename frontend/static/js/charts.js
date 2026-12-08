/* ==========================================================================
   LuminaAI Chart.js Wrapper with Live Light/Dark Theme Synchronization
   ========================================================================== */

(function () {
  const chartRegistry = new Map();
  const renderQueue = new Map();

  function getChartColors() {
    const isLight = (window.LuminaTheme && window.LuminaTheme.getTheme()) === "light";
    return {
      text: isLight ? "#475569" : "#94a3b8",
      heading: isLight ? "#0f172a" : "#f1f5f9",
      grid: isLight ? "rgba(15, 23, 42, 0.08)" : "rgba(148, 163, 184, 0.12)",
      tooltipBg: isLight ? "rgba(255, 255, 255, 0.96)" : "rgba(13, 19, 35, 0.96)",
      tooltipBorder: isLight ? "rgba(15, 23, 42, 0.14)" : "rgba(148, 163, 184, 0.25)",
    };
  }

  function mountChart(canvasId, configBuilder) {
    if (typeof window.Chart === "undefined") return null;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    if (chartRegistry.has(canvasId)) {
      chartRegistry.get(canvasId).destroy();
    }

    const colors = getChartColors();
    const config = configBuilder(colors);
    const chart = new window.Chart(canvas.getContext("2d"), config);
    chartRegistry.set(canvasId, chart);
    renderQueue.set(canvasId, configBuilder);
    return chart;
  }

  // Re-render all visible charts seamlessly when Light/Dark mode toggles
  window.addEventListener("themechange", () => {
    renderQueue.forEach((builder, canvasId) => {
      if (document.getElementById(canvasId)) {
        mountChart(canvasId, builder);
      }
    });
  });

  function renderSubjectBarChart(canvasId, subjects) {
    const assessed = (subjects || []).filter((s) => s.composite_score !== null);
    const items = assessed.length ? assessed : subjects || [];

    return mountChart(canvasId, (c) => ({
      type: "bar",
      data: {
        labels: items.map((s) => s.subject_name),
        datasets: [
          {
            label: "Mastery / Composite Score (%)",
            data: items.map((s) => s.composite_score ?? 0),
            backgroundColor: items.map((s) => s.accent_color || "#6366f1"),
            borderRadius: 8,
            maxBarThickness: 40,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: c.tooltipBg,
            titleColor: c.heading,
            bodyColor: c.text,
            borderColor: c.tooltipBorder,
            borderWidth: 1,
          },
        },
        scales: {
          x: {
            ticks: { color: c.text, font: { size: 11 } },
            grid: { display: false },
          },
          y: {
            min: 0,
            max: 100,
            ticks: { color: c.text, callback: (v) => `${v}%` },
            grid: { color: c.grid },
          },
        },
      },
    }));
  }

  function renderTrendLineChart(canvasId, trendData) {
    const history = (trendData && trendData.history) || [];
    const labels = history.map((h, i) => `Attempt ${i + 1}`);
    const scores = history.map((h) => h.score_percentage);

    const hasPrediction =
      trendData &&
      trendData.predicted_next_score !== null &&
      trendData.predicted_next_score !== undefined &&
      history.length > 0;

    const forecastData = new Array(scores.length).fill(null);
    if (hasPrediction) {
      labels.push("Predicted Next");
      forecastData[scores.length - 1] = scores[scores.length - 1];
      forecastData.push(trendData.predicted_next_score);
      scores.push(null);
    }

    return mountChart(canvasId, (c) => ({
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Quiz Score (%)",
            data: scores,
            borderColor: "#818cf8",
            backgroundColor: "rgba(129, 140, 248, 0.16)",
            fill: true,
            tension: 0.35,
            pointRadius: 5,
            pointBackgroundColor: "#ec4899",
          },
          ...(hasPrediction
            ? [
                {
                  label: trendData.is_ml_trained ? "ML Forecast" : "Baseline Forecast",
                  data: forecastData,
                  borderColor: "#34d399",
                  borderDash: [6, 5],
                  tension: 0.2,
                  pointRadius: 6,
                  pointBackgroundColor: "#34d399",
                },
              ]
            : []),
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: c.text } },
          tooltip: {
            backgroundColor: c.tooltipBg,
            titleColor: c.heading,
            bodyColor: c.text,
            borderColor: c.tooltipBorder,
            borderWidth: 1,
          },
        },
        scales: {
          x: {
            ticks: { color: c.text },
            grid: { display: false },
          },
          y: {
            min: 0,
            max: 100,
            ticks: { color: c.text, callback: (v) => `${v}%` },
            grid: { color: c.grid },
          },
        },
      },
    }));
  }

  function renderSubjectRadarChart(canvasId, subjects) {
    const items = subjects || [];
    return mountChart(canvasId, (c) => ({
      type: "radar",
      data: {
        labels: items.map((s) => s.subject_name),
        datasets: [
          {
            label: "Composite Mastery (%)",
            data: items.map((s) => s.composite_score ?? 0),
            borderColor: "#c084fc",
            backgroundColor: "rgba(192, 132, 252, 0.22)",
            pointBackgroundColor: "#22d3ee",
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: c.text } },
        },
        scales: {
          r: {
            min: 0,
            max: 100,
            ticks: { color: c.text, backdropColor: "transparent" },
            grid: { color: c.grid },
            angleLines: { color: c.grid },
            pointLabels: { color: c.heading, font: { size: 11 } },
          },
        },
      },
    }));
  }

  function renderTopicDistributionChart(canvasId, topicBreakdown) {
    const tb = topicBreakdown || {};
    const counts = [
      (tb.strong || []).length,
      (tb.developing || []).length,
      (tb.weak || []).length,
      (tb.unassessed || []).length,
    ];

    return mountChart(canvasId, (c) => ({
      type: "doughnut",
      data: {
        labels: ["Strong (80%+)", "Developing (65-79%)", "Weak (<65%)", "Unassessed"],
        datasets: [
          {
            data: counts,
            backgroundColor: ["#34d399", "#fbbf24", "#fb7185", "#64748b"],
            borderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        plugins: {
          legend: {
            position: "bottom",
            labels: { color: c.text, padding: 14 },
          },
        },
      },
    }));
  }

  window.LuminaCharts = {
    renderSubjectBarChart,
    renderTrendLineChart,
    renderSubjectRadarChart,
    renderTopicDistributionChart,
  };
})();
