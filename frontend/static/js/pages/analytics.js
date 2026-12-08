/* ==========================================================================
   LuminaAI Learning Analytics & Reports Controller
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const { apiFetch, escapeHtml, showToast, methodBadge, renderSkeletons } = window.LuminaUI;
  const { renderTrendLineChart, renderSubjectRadarChart, renderTopicDistributionChart } =
    window.LuminaCharts;

  async function loadAnalytics() {
    renderSkeletons(document.getElementById("analytics-kpis"), 4);

    try {
      const [ovRes, subjRes, repRes] = await Promise.all([
        apiFetch("/api/analytics/overview"),
        apiFetch("/api/analytics/subjects"),
        apiFetch("/api/analytics/reports"),
      ]);

      const overview = ovRes.data;
      const subjData = subjRes.data;
      const report = repRes.data;
      const sum = overview.overall_summary;

      document.getElementById("analytics-ml-summary").textContent =
        `Models active: ${overview.ml_metadata.trend_forecaster} & ${overview.ml_metadata.subject_clustering} · Readiness: ${subjData.ml_metadata.readiness_scoring}`;

      document.getElementById("analytics-kpis").innerHTML = `
        <div class="glass-card">
          <div class="card-subtitle">Composite Quiz Average</div>
          <div class="kpi-value rainbow-text">${sum.average_score}%</div>
          <div class="kpi-meta">${sum.pass_rate}% pass rate across ${sum.total_attempts} quizzes</div>
        </div>
        <div class="glass-card">
          <div class="card-subtitle">Completed Study Hours</div>
          <div class="kpi-value">${report.study_time.completed_session_hours}h</div>
          <div class="kpi-meta">${report.study_time.topic_study_hours}h topic study · Target ${report.study_time.daily_target_hours}h/day</div>
        </div>
        <div class="glass-card">
          <div class="card-subtitle">Strong Topics (80%+)</div>
          <div class="kpi-value" style="color:var(--accent-emerald);">${sum.strong_topic_count}</div>
          <div class="kpi-meta">${sum.strong_subject_count} strong subject(s)</div>
        </div>
        <div class="glass-card">
          <div class="card-subtitle">Weak Topics (&lt;65%)</div>
          <div class="kpi-value" style="color:var(--accent-rose);">${sum.weak_topic_count}</div>
          <div class="kpi-meta">${sum.weak_subject_count} subject(s) need focus</div>
        </div>
      `;

      // Charts & Badges
      document.getElementById("analytics-trend-badge").outerHTML = methodBadge(
        overview.trend_analysis.method
      );
      document.getElementById("analytics-cluster-badge").outerHTML = methodBadge(
        overview.ml_metadata.subject_clustering
      );
      document.getElementById("analytics-trend-desc").textContent =
        overview.trend_analysis.explanation;

      renderTrendLineChart("analytics-trend-chart", overview.trend_analysis);
      renderSubjectRadarChart("analytics-radar-chart", overview.subject_breakdown);
      renderTopicDistributionChart("analytics-topic-chart", overview.topic_breakdown);

      // Subject-wise Breakdown Table
      const subjects = subjData.subjects || [];
      document.getElementById("analytics-subject-table").innerHTML = `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>Subject</th><th>Score</th><th>Attempts</th><th>Pass Rate</th><th>Tier / Cluster</th></tr>
            </thead>
            <tbody>
              ${subjects
                .map(
                  (s) => `
                <tr>
                  <td><strong>${escapeHtml(s.subject_name)}</strong></td>
                  <td>${s.composite_score !== null ? `<strong>${s.composite_score}%</strong>` : "Unassessed"}</td>
                  <td>${s.attempt_count}</td>
                  <td>${s.pass_rate !== null ? `${s.pass_rate}%` : "-"}</td>
                  <td><span class="badge badge-${escapeHtml(s.status)}">${escapeHtml(
                    s.cluster_tier || s.status
                  )}</span></td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>`;

      // Strengths & Weaknesses
      const strongTopics = report.strengths.topics || [];
      document.getElementById("analytics-strengths").innerHTML = strongTopics.length
        ? strongTopics
            .map(
              (t) => `
            <div class="glass-card" style="padding:0.85rem 1rem;background:var(--bg-surface-strong);">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>${escapeHtml(t.topic_title)}</strong>
                <span class="badge badge-strong">${t.effective_score}%</span>
              </div>
              <div class="kpi-meta">${escapeHtml(t.subject_name || "")} &middot; ${escapeHtml(
                t.evidence_source.replaceAll("_", " ")
              )}</div>
            </div>`
            )
            .join("")
        : `<div class="empty-state"><h3>No mastered topics yet</h3><p>Score 80%+ on a quiz or mark topics completed to build your strengths list.</p></div>`;

      const weakTopics = [
        ...(report.focus_areas.weak_topics || []),
        ...(report.focus_areas.developing_topics || []),
      ];
      document.getElementById("analytics-weaknesses").innerHTML = weakTopics.length
        ? weakTopics
            .map(
              (t) => `
            <div class="glass-card" style="padding:0.85rem 1rem;background:var(--bg-surface-strong);">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>${escapeHtml(t.topic_title)}</strong>
                <span class="badge badge-${escapeHtml(t.status)}">${t.effective_score}%</span>
              </div>
              <div class="kpi-meta">${escapeHtml(t.subject_name || "")} &middot; Recommended for targeted practice</div>
            </div>`
            )
            .join("")
        : `<div class="empty-state"><h3>No weak topics flagged</h3><p>Great work! Keep challenging yourself with new modules.</p></div>`;
    } catch (err) {
      showToast(err.message, "error", "Analytics Error");
    }
  }

  document.getElementById("refresh-analytics-btn").addEventListener("click", loadAnalytics);
  loadAnalytics();
});
