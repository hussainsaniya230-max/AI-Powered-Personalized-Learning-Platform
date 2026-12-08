/* ==========================================================================
   LuminaAI Dashboard Page Controller
   ========================================================================== */

document.addEventListener("DOMContentLoaded", async () => {
  const { apiFetch, escapeHtml, showToast, methodBadge, syncTopbarUser } = window.LuminaUI;
  const { renderSubjectBarChart, renderTrendLineChart } = window.LuminaCharts;

  const kpiContainer = document.getElementById("dashboard-kpis");
  const recsContainer = document.getElementById("dash-recommendations");
  const sessionsContainer = document.getElementById("dash-upcoming-sessions");
  const attemptsContainer = document.getElementById("dash-recent-attempts");
  const pathContainer = document.getElementById("dash-learning-path");

  try {
    const res = await apiFetch("/api/dashboard");
    const data = res.data;
    const user = data.user || {};
    const stats = data.stats;

    // 0. Hydrate authenticated student banner & topbar from live session API
    const trackBadge = document.getElementById("hero-track-badge");
    const heroName = document.getElementById("hero-student-name");
    const heroGoal = document.getElementById("hero-goal");
    if (trackBadge) {
      trackBadge.textContent = `${user.educational_background || "General"} Track`;
    }
    if (heroName) {
      heroName.textContent = user.full_name || user.username || "Student";
    }
    if (heroGoal) {
      heroGoal.textContent = `Goal: ${user.learning_goal || "Master your study goals"}`;
    }
    syncTopbarUser(user);

    // 1. Render KPI Cards
    const completionPct =
      stats.total_topics_count > 0
        ? Math.round((stats.completed_topics_count / stats.total_topics_count) * 100)
        : 0;

    kpiContainer.innerHTML = `
      <div class="glass-card interactive">
        <div class="card-subtitle">Average Quiz Score</div>
        <div class="kpi-value rainbow-text">${stats.average_score}%</div>
        <div class="kpi-meta">${stats.total_attempts} attempt(s) &middot; ${stats.pass_rate}% pass rate</div>
      </div>
      <div class="glass-card interactive">
        <div class="card-subtitle">Topics Completed</div>
        <div class="kpi-value">${stats.completed_topics_count} / ${stats.total_topics_count}</div>
        <div class="progress-track" style="margin-top:0.55rem;">
          <div class="progress-fill" style="width:${completionPct}%;"></div>
        </div>
      </div>
      <div class="glass-card interactive">
        <div class="card-subtitle">Experience &amp; Streak</div>
        <div class="kpi-value">${stats.total_xp} XP</div>
        <div class="kpi-meta">${stats.streak_days}-day streak &middot; ${stats.strong_subject_count} strong subject(s)</div>
      </div>
      <div class="glass-card interactive">
        <div class="card-subtitle">Study Hours Logged</div>
        <div class="kpi-value">${stats.study_hours_logged}h</div>
        <div class="kpi-meta">${stats.planned_sessions_today} session(s) planned today</div>
      </div>
    `;

    // 2. Render Charts & Provenance Badges
    document.getElementById("cluster-method-badge").outerHTML = methodBadge(
      data.ml_metadata.subject_clustering
    );
    document.getElementById("trend-method-badge").outerHTML = methodBadge(
      data.ml_metadata.trend_forecaster
    );
    document.getElementById("trend-subtitle").textContent =
      data.trend_analysis.explanation || "Chronological quiz score trajectory";

    renderSubjectBarChart("dash-subject-chart", data.subject_performance);
    renderTrendLineChart("dash-trend-chart", data.trend_analysis);

    // 3. Render AI Recommendations
    const recs = data.recommendations || [];
    if (!recs.length) {
      recsContainer.innerHTML = `<div class="empty-state"><h3>No active recommendations</h3><p>Take a quiz or add a custom course to generate personalized AI insights.</p></div>`;
    } else {
      recsContainer.innerHTML = recs
        .map(
          (r) => `
        <div class="glass-card" style="padding:1rem;background:var(--bg-surface-strong);">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;">
            <strong>${escapeHtml(r.title)}</strong>
            <div style="display:flex;gap:0.4rem;align-items:center;">
              <span class="badge badge-${r.recommendation_type === "weak_topic" ? "weak" : "neutral"}">${escapeHtml(
            r.recommendation_type.replace("_", " ")
          )}</span>
              ${methodBadge(r.source_method)}
            </div>
          </div>
          <p class="card-subtitle" style="margin-top:0.35rem;">${escapeHtml(r.message)}</p>
        </div>`
        )
        .join("");
    }

    // 4. Render Upcoming Study Sessions
    const sessions = data.upcoming_sessions || [];
    if (!sessions.length) {
      sessionsContainer.innerHTML = `
        <div class="empty-state">
          <h3>Schedule is clear</h3>
          <p style="margin-bottom:0.85rem;">Use the AI Smart Planner to auto-build your weekly study blocks.</p>
          <a href="/planner" class="btn btn-primary btn-sm">Generate Schedule</a>
        </div>`;
    } else {
      sessionsContainer.innerHTML = sessions
        .map(
          (s) => `
        <div class="glass-card" style="padding:0.9rem 1rem;background:var(--bg-surface-strong);border-left:4px solid ${escapeHtml(
          s.accent_color || "#6366f1"
        )};">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;">
            <strong>${escapeHtml(s.title)}</strong>
            <span class="badge badge-${escapeHtml(s.priority)}">${escapeHtml(s.priority)}</span>
          </div>
          <div class="kpi-meta">${escapeHtml(s.scheduled_date)} &middot; ${escapeHtml(
            s.start_time
          )}–${escapeHtml(s.end_time)} (${escapeHtml(s.subject_name || "General")})</div>
        </div>`
        )
        .join("");
    }

    // 5. Render Recent Quiz Attempts
    const attempts = data.recent_attempts || [];
    if (!attempts.length) {
      attemptsContainer.innerHTML = `<div class="empty-state"><h3>No quizzes taken yet</h3><p>Start an interactive assessment to unlock ML trend predictions.</p></div>`;
    } else {
      attemptsContainer.innerHTML = `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>Quiz</th><th>Subject</th><th>Score</th><th>Status</th></tr>
            </thead>
            <tbody>
              ${attempts
                .map(
                  (a) => `
                <tr>
                  <td><strong>${escapeHtml(a.quiz_title)}</strong></td>
                  <td>${escapeHtml(a.subject_name || "-")}</td>
                  <td><strong>${a.score_percentage}%</strong></td>
                  <td><span class="badge badge-${a.passed ? "strong" : "weak"}">${
                    a.passed ? "Passed" : "Needs Review"
                  }</span></td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>`;
    }

    // 6. Render Active Learning Path
    const path = data.learning_path;
    if (!path || !(path.steps || []).length) {
      pathContainer.innerHTML = `<div class="empty-state"><h3>No learning path yet</h3><p>Generate an adaptive path tailored to your goals.</p></div>`;
    } else {
      document.getElementById("dash-path-subtitle").textContent = `${path.title} (${path.completion_percentage}% complete)`;
      pathContainer.innerHTML = path.steps
        .slice(0, 4)
        .map(
          (step) => `
        <div class="glass-card" style="padding:0.85rem 1rem;background:var(--bg-surface-strong);">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;">
            <span><strong>#${step.step_order}</strong> ${escapeHtml(step.topic_title)}</span>
            <span class="badge badge-${escapeHtml(step.status)}">${escapeHtml(
            step.status.replace("_", " ")
          )}</span>
          </div>
          <div class="kpi-meta">${escapeHtml(step.subject_name || "")} &middot; ${escapeHtml(
            step.ai_reason
          )}</div>
        </div>`
        )
        .join("");
    }
  } catch (err) {
    showToast(err.message, "error", "Dashboard Error");
  }
});
