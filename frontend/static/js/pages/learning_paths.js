/* ==========================================================================
   LuminaAI Adaptive Learning Paths & AI Recommendations Controller
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const {
    apiFetch,
    escapeHtml,
    showToast,
    setButtonLoading,
    methodBadge,
    renderSkeletons,
  } = window.LuminaUI;

  const pathsContainer = document.getElementById("learning-paths-container");
  const recsList = document.getElementById("ai-recs-list");
  const readinessList = document.getElementById("readiness-list");
  const subjectSelect = document.getElementById("path-subject-select");

  async function loadSubjects() {
    const res = await apiFetch("/api/subjects");
    const subjects = res.data.subjects || [];
    subjectSelect.innerHTML =
      `<option value="">All Subjects (Global Roadmap)</option>` +
      subjects.map((s) => `<option value="${s.id}">${escapeHtml(s.name)}</option>`).join("");
  }

  async function loadPaths() {
    renderSkeletons(pathsContainer, 1);
    try {
      const res = await apiFetch("/api/learning-paths");
      renderPaths(res.data.learning_paths || []);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderPaths(paths) {
    if (!paths.length) {
      pathsContainer.innerHTML = `<div class="empty-state"><h3>No learning paths yet</h3><p>Click Generate Adaptive Path to create a personalized study roadmap.</p></div>`;
      return;
    }

    pathsContainer.innerHTML = paths
      .map(
        (path) => `
      <div class="glass-card">
        <div class="card-header">
          <div>
            <div style="display:flex;gap:0.45rem;align-items:center;margin-bottom:0.25rem;">
              <span class="badge badge-ml">AI Adaptive</span>
              <span class="badge badge-neutral">${escapeHtml(path.subject_name || "All Subjects")}</span>
            </div>
            <h3 class="card-title" style="font-size:1.15rem;">${escapeHtml(path.title)}</h3>
            <p class="card-subtitle">${escapeHtml(path.description)}</p>
          </div>
          <div style="min-width:160px;text-align:right;">
            <strong>${path.completed_steps}/${path.total_steps} completed (${path.completion_percentage}%)</strong>
            <div class="progress-track" style="margin-top:0.4rem;">
              <div class="progress-fill" style="width:${path.completion_percentage}%;"></div>
            </div>
          </div>
        </div>

        <div class="stack-sm">
          ${(path.steps || [])
            .map(
              (step) => `
            <div class="glass-card" style="padding:0.95rem 1rem;background:var(--bg-surface-strong);">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;">
                <div>
                  <div style="display:flex;gap:0.4rem;align-items:center;margin-bottom:0.25rem;">
                    <span class="badge badge-${escapeHtml(step.priority_label)}">Step #${step.step_order} · ${escapeHtml(
                step.priority_label
              )}</span>
                    <span class="badge badge-neutral">${escapeHtml(step.subject_name || "")}</span>
                    <span class="badge badge-neutral">${step.estimated_minutes} min</span>
                  </div>
                  <strong>${escapeHtml(step.topic_title)}</strong>
                  <p class="card-subtitle" style="margin-top:0.2rem;">${escapeHtml(step.ai_reason)}</p>
                </div>
                <select
                  class="form-control"
                  style="width:auto;padding:0.38rem 0.6rem;font-size:0.82rem;"
                  data-step-path="${path.id}"
                  data-step-id="${step.id}"
                >
                  <option value="recommended" ${step.status === "recommended" ? "selected" : ""}>Recommended</option>
                  <option value="in_progress" ${step.status === "in_progress" ? "selected" : ""}>In Progress</option>
                  <option value="completed" ${step.status === "completed" ? "selected" : ""}>Completed</option>
                </select>
              </div>
            </div>`
            )
            .join("")}
        </div>
      </div>`
      )
      .join("");
  }

  async function loadRecommendations() {
    renderSkeletons(recsList, 3);
    try {
      const res = await apiFetch("/api/recommendations");
      renderRecommendations(res.data);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderRecommendations(data) {
    const recs = data.recommendations || [];
    if (!recs.length) {
      recsList.innerHTML = `<div class="empty-state"><h3>All caught up!</h3><p>Click Refresh AI Insights to generate fresh suggestions.</p></div>`;
    } else {
      recsList.innerHTML = recs
        .map(
          (r) => `
        <div class="glass-card" style="padding:1rem;background:var(--bg-surface-strong);opacity:${
          r.is_completed ? "0.68" : "1"
        };">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.6rem;flex-wrap:wrap;">
            <div>
              <div style="display:flex;gap:0.4rem;flex-wrap:wrap;margin-bottom:0.3rem;">
                ${methodBadge(r.source_method)}
                <span class="badge badge-neutral">${Math.round((r.confidence_score || 0.8) * 100)}% confidence</span>
              </div>
              <strong>${escapeHtml(r.title)}</strong>
            </div>
            ${
              r.id
                ? `<div class="toolbar-group">
                     ${
                       !r.is_completed
                         ? `<button type="button" class="btn btn-primary btn-sm" data-complete-rec="${r.id}">Done</button>`
                         : `<span class="badge badge-completed">Completed</span>`
                     }
                     <button type="button" class="btn btn-ghost btn-sm" data-dismiss-rec="${r.id}">Dismiss</button>
                   </div>`
                : ""
            }
          </div>
          <p class="card-subtitle" style="margin-top:0.4rem;">${escapeHtml(r.message)}</p>
        </div>`
        )
        .join("");
    }

    const readiness = data.quiz_readiness || {};
    const badgeEl = document.getElementById("readiness-method-badge");
    if (badgeEl) badgeEl.outerHTML = methodBadge(readiness.method);

    const preds = readiness.predictions || [];
    readinessList.innerHTML = preds.length
      ? preds
          .map((p) => {
            const pct = Math.round((p.predicted_pass_probability || 0) * 100);
            return `
            <div class="glass-card" style="padding:0.85rem 1rem;background:var(--bg-surface-strong);">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.35rem;">
                <strong>${escapeHtml(p.quiz_title)}</strong>
                <span class="badge badge-${pct >= 70 ? "strong" : pct >= 50 ? "developing" : "weak"}">${pct}% pass odds</span>
              </div>
              <div class="progress-track">
                <div class="progress-fill" style="width:${pct}%;"></div>
              </div>
              <div class="kpi-meta" style="margin-top:0.3rem;">${escapeHtml(
                p.subject_name || ""
              )} &middot; ${escapeHtml(p.difficulty)}</div>
            </div>`;
          })
          .join("")
      : `<div class="empty-state"><p>No active quizzes available for readiness scoring.</p></div>`;
  }

  document.getElementById("generate-path-btn").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    setButtonLoading(btn, true);
    try {
      const sid = subjectSelect.value ? parseInt(subjectSelect.value, 10) : null;
      await apiFetch("/api/learning-paths/generate", {
        method: "POST",
        body: { subject_id: sid, max_steps: 8 },
      });
      showToast("Adaptive learning path generated!", "success");
      await loadPaths();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  document.getElementById("refresh-recs-btn").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    setButtonLoading(btn, true);
    try {
      const res = await apiFetch("/api/recommendations/generate", {
        method: "POST",
        body: { limit: 6 },
      });
      renderRecommendations(res.data);
      showToast("AI recommendations refreshed from your latest progress.", "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  document.addEventListener("change", async (e) => {
    const pathId = e.target.getAttribute("data-step-path");
    const stepId = e.target.getAttribute("data-step-id");
    if (!pathId || !stepId) return;
    try {
      await apiFetch(`/api/learning-paths/${pathId}/steps/${stepId}`, {
        method: "PATCH",
        body: { status: e.target.value },
      });
      showToast("Learning path milestone updated!", "success");
      loadPaths();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.addEventListener("click", async (e) => {
    const completeId = e.target.getAttribute("data-complete-rec");
    if (completeId) {
      try {
        await apiFetch(`/api/recommendations/${completeId}`, {
          method: "PATCH",
          body: { is_completed: true },
        });
        showToast("Recommendation marked completed!", "success");
        loadRecommendations();
      } catch (err) {
        showToast(err.message, "error");
      }
    }

    const dismissId = e.target.getAttribute("data-dismiss-rec");
    if (dismissId) {
      try {
        await apiFetch(`/api/recommendations/${dismissId}`, {
          method: "PATCH",
          body: { is_dismissed: true },
        });
        showToast("Recommendation dismissed.", "info");
        loadRecommendations();
      } catch (err) {
        showToast(err.message, "error");
      }
    }
  });

  loadSubjects();
  loadPaths();
  loadRecommendations();
});
