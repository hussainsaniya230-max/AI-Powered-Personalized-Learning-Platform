/* ==========================================================================
   LuminaAI Smart Study Planner & Timetable Controller
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const {
    apiFetch,
    escapeHtml,
    showToast,
    openModal,
    closeModal,
    clearFormErrors,
    setFieldError,
    setButtonLoading,
    renderSkeletons,
  } = window.LuminaUI;

  const grid = document.getElementById("planner-sessions-grid");
  const statusFilter = document.getElementById("planner-status-filter");
  const startFilter = document.getElementById("planner-start-filter");
  const sessionForm = document.getElementById("session-form");
  const subjSelect = document.getElementById("session-subject-select");
  const topicSelect = document.getElementById("session-topic-select");

  let subjectsCache = [];
  let sessionsCache = [];

  const todayIso = new Date().toISOString().slice(0, 10);

  async function loadSubjects() {
    const res = await apiFetch("/api/subjects?include_topics=true");
    subjectsCache = res.data.subjects || [];
    subjSelect.innerHTML = subjectsCache
      .map((s) => `<option value="${s.id}">${escapeHtml(s.name)}</option>`)
      .join("");
    syncTopicsForSubject();
  }

  function syncTopicsForSubject(selectedTopicId = "") {
    const sid = parseInt(subjSelect.value, 10);
    const subj = subjectsCache.find((s) => s.id === sid);
    const topics = (subj && subj.topics) || [];
    topicSelect.innerHTML =
      `<option value="">General Subject Review</option>` +
      topics.map((t) => `<option value="${t.id}">${escapeHtml(t.title)}</option>`).join("");
    if (selectedTopicId) topicSelect.value = String(selectedTopicId);
  }

  subjSelect.addEventListener("change", () => syncTopicsForSubject());

  async function loadSessions() {
    renderSkeletons(grid, 3);
    const params = new URLSearchParams();
    if (statusFilter.value) params.set("status", statusFilter.value);
    if (startFilter.value) params.set("start_date", startFilter.value);

    try {
      const res = await apiFetch(`/api/planner/sessions?${params.toString()}`);
      sessionsCache = res.data.sessions || [];
      renderSessions();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderSessions() {
    if (!sessionsCache.length) {
      grid.innerHTML = `
        <div class="empty-state">
          <h3>No study sessions scheduled</h3>
          <p style="margin-bottom:1rem;">Add a study block manually or let the AI scheduler fill your week.</p>
          <button type="button" class="btn btn-primary" onclick="document.getElementById('open-ai-plan-btn').click()">
            &#10024; Generate Smart Timetable
          </button>
        </div>`;
      return;
    }

    // Group by date
    const grouped = {};
    sessionsCache.forEach((s) => {
      grouped[s.scheduled_date] = grouped[s.scheduled_date] || [];
      grouped[s.scheduled_date].push(s);
    });

    grid.innerHTML = Object.entries(grouped)
      .map(
        ([dateStr, items]) => `
      <div class="glass-card">
        <div class="card-header">
          <h3 class="card-title">${escapeHtml(dateStr)} ${
          dateStr === todayIso ? '<span class="badge badge-ml" style="margin-left:0.4rem;">Today</span>' : ""
        }</h3>
          <span class="badge badge-neutral">${items.length} session(s)</span>
        </div>
        <div class="stack-sm">
          ${items
            .map(
              (s) => `
            <div class="glass-card" style="padding:1rem;background:var(--bg-surface-strong);border-left:4px solid ${escapeHtml(
              s.accent_color || "#6366f1"
            )};">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.75rem;flex-wrap:wrap;">
                <div>
                  <div style="display:flex;gap:0.4rem;flex-wrap:wrap;margin-bottom:0.35rem;">
                    <span class="badge badge-${escapeHtml(s.priority)}">${escapeHtml(s.priority)}</span>
                    <span class="badge badge-${escapeHtml(s.status)}">${escapeHtml(
                s.status.replace("_", " ")
              )}</span>
                    ${
                      s.is_ai_suggested
                        ? '<span class="badge badge-ml">AI Scheduled</span>'
                        : ""
                    }
                  </div>
                  <strong style="font-size:1rem;">${escapeHtml(s.title)}</strong>
                  <div class="kpi-meta">
                    ${escapeHtml(s.start_time)} – ${escapeHtml(s.end_time)} (${s.duration_minutes} min)
                    &middot; ${escapeHtml(s.subject_name || "General")}
                    ${s.topic_title ? ` &middot; ${escapeHtml(s.topic_title)}` : ""}
                  </div>
                  ${
                    s.notes
                      ? `<p class="card-subtitle" style="margin-top:0.35rem;">${escapeHtml(s.notes)}</p>`
                      : ""
                  }
                </div>
                <div class="toolbar-group">
                  ${
                    s.status !== "completed"
                      ? `<button type="button" class="btn btn-primary btn-sm" data-complete-session="${s.id}">Complete (+20 XP)</button>`
                      : ""
                  }
                  <button type="button" class="btn btn-secondary btn-sm" data-edit-session="${s.id}">Edit</button>
                  <button type="button" class="btn btn-danger btn-sm" data-delete-session="${s.id}">Delete</button>
                </div>
              </div>
            </div>`
            )
            .join("")}
        </div>
      </div>`
      )
      .join("");
  }

  document.getElementById("open-session-modal-btn").addEventListener("click", () => {
    clearFormErrors(sessionForm);
    sessionForm.reset();
    sessionForm.session_id.value = "";
    sessionForm.scheduled_date.value = todayIso;
    sessionForm.start_time.value = "17:00";
    sessionForm.duration_minutes.value = "60";
    syncTopicsForSubject();
    document.getElementById("session-modal-title").textContent = "Schedule Study Session";
    openModal("session-modal");
  });

  sessionForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(sessionForm);

    const id = sessionForm.session_id.value;
    const payload = {
      title: sessionForm.title.value.trim(),
      subject_id: parseInt(sessionForm.subject_id.value, 10),
      topic_id: sessionForm.topic_id.value ? parseInt(sessionForm.topic_id.value, 10) : null,
      scheduled_date: sessionForm.scheduled_date.value,
      start_time: sessionForm.start_time.value,
      duration_minutes: parseInt(sessionForm.duration_minutes.value || "60", 10),
      priority: sessionForm.priority.value,
      status: sessionForm.status.value,
      notes: sessionForm.notes.value.trim(),
    };

    const btn = document.getElementById("save-session-btn");
    setButtonLoading(btn, true);
    try {
      await apiFetch(id ? `/api/planner/sessions/${id}` : "/api/planner/sessions", {
        method: id ? "PATCH" : "POST",
        body: payload,
      });
      closeModal("session-modal");
      showToast(id ? "Session updated!" : "Study session scheduled!", "success");
      loadSessions();
    } catch (err) {
      setFieldError(sessionForm, err.field, err.message);
      showToast(err.message, "error", "Scheduling Error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // AI Smart Generator
  const aiForm = document.getElementById("ai-plan-form");
  document.getElementById("open-ai-plan-btn").addEventListener("click", () => {
    aiForm.start_date.value = todayIso;
    openModal("ai-plan-modal");
  });

  aiForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("run-ai-plan-btn");
    setButtonLoading(btn, true);
    try {
      const res = await apiFetch("/api/planner/generate", {
        method: "POST",
        body: {
          days: parseInt(aiForm.days.value || "7", 10),
          start_date: aiForm.start_date.value || todayIso,
          preferred_start_hour: parseInt(aiForm.preferred_start_hour.value || "17", 10),
        },
      });
      closeModal("ai-plan-modal");
      showToast(res.message || "AI timetable generated!", "success");
      loadSessions();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  document.addEventListener("click", async (e) => {
    const completeId = e.target.getAttribute("data-complete-session");
    if (completeId) {
      try {
        const res = await apiFetch(`/api/planner/sessions/${completeId}`, {
          method: "PATCH",
          body: { status: "completed" },
        });
        const topXp = document.getElementById("topbar-xp");
        if (topXp) topXp.textContent = `${res.data.total_xp} XP`;
        showToast(`Completed! +${res.data.xp_awarded} XP earned.`, "success");
        loadSessions();
      } catch (err) {
        showToast(err.message, "error");
      }
    }

    const editId = e.target.getAttribute("data-edit-session");
    if (editId) {
      const s = sessionsCache.find((x) => x.id === parseInt(editId, 10));
      if (!s) return;
      clearFormErrors(sessionForm);
      sessionForm.session_id.value = s.id;
      sessionForm.title.value = s.title;
      sessionForm.subject_id.value = s.subject_id;
      syncTopicsForSubject(s.topic_id || "");
      sessionForm.scheduled_date.value = s.scheduled_date;
      sessionForm.start_time.value = s.start_time;
      sessionForm.duration_minutes.value = s.duration_minutes;
      sessionForm.priority.value = s.priority;
      sessionForm.status.value = s.status;
      sessionForm.notes.value = s.notes || "";
      document.getElementById("session-modal-title").textContent = "Edit Study Session";
      openModal("session-modal");
    }

    const delId = e.target.getAttribute("data-delete-session");
    if (delId && confirm("Remove this study session?")) {
      try {
        await apiFetch(`/api/planner/sessions/${delId}`, { method: "DELETE" });
        showToast("Study session removed.", "success");
        loadSessions();
      } catch (err) {
        showToast(err.message, "error");
      }
    }
  });

  statusFilter.addEventListener("change", loadSessions);
  startFilter.addEventListener("change", loadSessions);

  loadSubjects().then(loadSessions);
});
