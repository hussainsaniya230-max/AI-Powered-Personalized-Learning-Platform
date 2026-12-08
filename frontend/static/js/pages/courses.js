/* ==========================================================================
   LuminaAI Courses, Subjects, Topics & Progress Page Controller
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

  const coursesGrid = document.getElementById("courses-grid");
  const subjectsGrid = document.getElementById("subjects-grid");
  const searchInput = document.getElementById("curriculum-search");
  const filterSelect = document.getElementById("curriculum-filter");

  let allCourses = [];
  let allSubjects = [];

  async function loadCurriculum() {
    renderSkeletons(coursesGrid, 3);
    renderSkeletons(subjectsGrid, 2);

    const search = encodeURIComponent(searchInput.value.trim());
    const customOnly = filterSelect.value === "custom" ? "&custom_only=true" : "";

    try {
      const [cRes, sRes] = await Promise.all([
        apiFetch(`/api/courses?include_subjects=true&search=${search}`),
        apiFetch(`/api/subjects?include_topics=true&search=${search}${customOnly}`),
      ]);
      allCourses = cRes.data.courses || [];
      allSubjects = sRes.data.subjects || [];
      renderCourses();
      renderSubjects();
      populateCourseDropdown();
    } catch (err) {
      showToast(err.message, "error", "Failed to load curriculum");
    }
  }

  function populateCourseDropdown() {
    const select = document.getElementById("subject-course-select");
    if (!select) return;
    const currentVal = select.value;
    select.innerHTML =
      `<option value="">Standalone Subject</option>` +
      allCourses
        .map((c) => `<option value="${c.id}">${escapeHtml(c.title)}</option>`)
        .join("");
    select.value = currentVal;
  }

  function renderCourses() {
    document.getElementById("courses-count").textContent = `${allCourses.length} course(s)`;
    if (!allCourses.length) {
      coursesGrid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1;">
          <h3>No custom courses yet</h3>
          <p>Create a course for any discipline (Medicine, Finance, Arts, Law, Engineering, etc.).</p>
        </div>`;
      return;
    }

    coursesGrid.innerHTML = allCourses
      .map(
        (c) => `
      <div class="glass-card interactive" style="border-top:4px solid ${escapeHtml(
        c.accent_color || "#6366f1"
      )};">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">
          <div>
            <span class="badge badge-neutral" style="margin-bottom:0.4rem;">${escapeHtml(
              c.educational_stream
            )}</span>
            <h3 class="card-title">${escapeHtml(c.title)}</h3>
          </div>
          <span class="badge badge-${escapeHtml(c.difficulty_level)}">${escapeHtml(
          c.difficulty_level
        )}</span>
        </div>
        <p class="card-subtitle" style="margin:0.5rem 0 0.75rem;">${escapeHtml(
          c.description || c.learning_goal || "Custom personalized course."
        )}</p>
        <div class="kpi-meta" style="margin-bottom:0.85rem;">${c.subject_count} subject(s) linked</div>
        ${
          c.is_custom
            ? `<div class="toolbar-group">
                 <button type="button" class="btn btn-secondary btn-sm" data-edit-course="${c.id}">Edit</button>
                 <button type="button" class="btn btn-danger btn-sm" data-delete-course="${c.id}">Delete</button>
               </div>`
            : ""
        }
      </div>`
      )
      .join("");
  }

  function renderSubjects() {
    document.getElementById("subjects-count").textContent = `${allSubjects.length} subject(s)`;
    if (!allSubjects.length) {
      subjectsGrid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1;">
          <h3>No subjects match your filter</h3>
          <p>Try clearing your search or create a brand-new custom subject.</p>
        </div>`;
      return;
    }

    subjectsGrid.innerHTML = allSubjects
      .map((s) => {
        const topics = s.topics || [];
        const completedCount = topics.filter(
          (t) => t.progress && t.progress.status === "completed"
        ).length;
        const pct = topics.length ? Math.round((completedCount / topics.length) * 100) : 0;

        return `
        <div class="glass-card" style="border-left:4px solid ${escapeHtml(
          s.accent_color || "#6366f1"
        )};">
          <div class="card-header">
            <div>
              <div style="display:flex;gap:0.4rem;flex-wrap:wrap;margin-bottom:0.35rem;">
                <span class="badge badge-neutral">${escapeHtml(s.category)}</span>
                ${
                  s.is_custom
                    ? `<span class="badge badge-ml">Custom</span>`
                    : `<span class="badge badge-rule">Core</span>`
                }
                ${
                  s.course_title
                    ? `<span class="badge badge-neutral">${escapeHtml(s.course_title)}</span>`
                    : ""
                }
              </div>
              <h3 class="card-title" style="font-size:1.12rem;">${escapeHtml(s.name)}</h3>
            </div>
            <div class="toolbar-group">
              <button type="button" class="btn btn-primary btn-sm" data-add-topic="${s.id}">+ Topic</button>
              ${
                s.is_custom
                  ? `<button type="button" class="btn btn-secondary btn-sm" data-edit-subject="${s.id}">Edit</button>
                     <button type="button" class="btn btn-danger btn-sm" data-delete-subject="${s.id}">Delete</button>`
                  : ""
              }
            </div>
          </div>
          <p class="card-subtitle" style="margin-bottom:0.8rem;">${escapeHtml(s.description)}</p>
          <div style="display:flex;justify-content:space-between;font-size:0.8rem;margin-bottom:0.35rem;">
            <span>Progress: ${completedCount}/${topics.length} topics</span>
            <strong>${pct}%</strong>
          </div>
          <div class="progress-track" style="margin-bottom:1rem;">
            <div class="progress-fill" style="width:${pct}%;"></div>
          </div>

          <div class="stack-sm">
            ${
              topics.length
                ? topics
                    .map((t) => {
                      const status = (t.progress && t.progress.status) || "not_started";
                      const mastery =
                        t.progress && t.progress.mastery_score !== undefined
                          ? t.progress.mastery_score
                          : 0;
                      return `
                      <div class="glass-card" style="padding:0.8rem 0.95rem;background:var(--bg-surface-strong);">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;">
                          <div>
                            <strong>${escapeHtml(t.title)}</strong>
                            <div class="kpi-meta">${escapeHtml(
                              t.difficulty
                            )} &middot; ${t.estimated_minutes} min &middot; Mastery: ${mastery}%</div>
                          </div>
                          <div class="toolbar-group">
                            <select class="form-control" style="padding:0.32rem 0.55rem;font-size:0.78rem;width:auto;" data-topic-status="${t.id}">
                              <option value="not_started" ${status === "not_started" ? "selected" : ""}>Not Started</option>
                              <option value="in_progress" ${status === "in_progress" ? "selected" : ""}>In Progress</option>
                              <option value="completed" ${status === "completed" ? "selected" : ""}>Completed (+XP)</option>
                            </select>
                            ${
                              t.is_custom
                                ? `<button type="button" class="btn btn-ghost btn-sm" data-edit-topic="${t.id}" data-subject-id="${s.id}">Edit</button>
                                   <button type="button" class="btn btn-danger btn-sm" data-delete-topic="${t.id}">&times;</button>`
                                : ""
                            }
                          </div>
                        </div>
                      </div>`;
                    })
                    .join("")
                : `<div class="kpi-meta">No topics yet. Click <strong>+ Topic</strong> to add your first module.</div>`
            }
          </div>
        </div>`;
      })
      .join("");
  }

  // Search & Filter listeners
  let searchTimer;
  searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadCurriculum, 260);
  });
  filterSelect.addEventListener("change", loadCurriculum);

  // Course Modal & Form
  const courseForm = document.getElementById("course-form");
  document.getElementById("open-course-modal-btn").addEventListener("click", () => {
    clearFormErrors(courseForm);
    courseForm.reset();
    courseForm.course_id.value = "";
    document.getElementById("course-modal-title").textContent = "Create Custom Course";
    openModal("course-modal");
  });

  courseForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(courseForm);
    const id = courseForm.course_id.value;
    const payload = {
      title: courseForm.title.value.trim(),
      educational_stream: courseForm.educational_stream.value.trim() || "General",
      difficulty_level: courseForm.difficulty_level.value,
      learning_goal: courseForm.learning_goal.value.trim(),
      description: courseForm.description.value.trim(),
      accent_color: courseForm.accent_color.value,
    };
    const btn = document.getElementById("save-course-btn");
    setButtonLoading(btn, true);
    try {
      await apiFetch(id ? `/api/courses/${id}` : "/api/courses", {
        method: id ? "PATCH" : "POST",
        body: payload,
      });
      closeModal("course-modal");
      showToast(id ? "Course updated." : "Custom course created!", "success");
      await loadCurriculum();
    } catch (err) {
      setFieldError(courseForm, err.field, err.message);
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // Subject Modal & Form
  const subjectForm = document.getElementById("subject-form");
  document.getElementById("open-subject-modal-btn").addEventListener("click", () => {
    clearFormErrors(subjectForm);
    subjectForm.reset();
    subjectForm.subject_id.value = "";
    document.getElementById("subject-modal-title").textContent = "Create Custom Subject";
    openModal("subject-modal");
  });

  subjectForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(subjectForm);
    const id = subjectForm.subject_id.value;
    const cid = subjectForm.course_id.value;
    const payload = {
      name: subjectForm.name.value.trim(),
      category: subjectForm.category.value.trim() || "Custom",
      course_id: cid ? parseInt(cid, 10) : null,
      difficulty_level: subjectForm.difficulty_level.value,
      accent_color: subjectForm.accent_color.value,
      description: subjectForm.description.value.trim(),
    };
    const btn = document.getElementById("save-subject-btn");
    setButtonLoading(btn, true);
    try {
      await apiFetch(id ? `/api/subjects/${id}` : "/api/subjects", {
        method: id ? "PATCH" : "POST",
        body: payload,
      });
      closeModal("subject-modal");
      showToast(id ? "Subject updated." : "Custom subject created!", "success");
      await loadCurriculum();
    } catch (err) {
      setFieldError(subjectForm, err.field, err.message);
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // Topic Modal & Form
  const topicForm = document.getElementById("topic-form");
  topicForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(topicForm);
    const id = topicForm.topic_id.value;
    const concepts = topicForm.key_concepts.value
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
    const payload = {
      subject_id: parseInt(topicForm.subject_id.value, 10),
      title: topicForm.title.value.trim(),
      difficulty: topicForm.difficulty.value,
      estimated_minutes: parseInt(topicForm.estimated_minutes.value || "45", 10),
      description: topicForm.description.value.trim(),
      key_concepts: concepts,
    };
    const btn = document.getElementById("save-topic-btn");
    setButtonLoading(btn, true);
    try {
      await apiFetch(id ? `/api/topics/${id}` : "/api/topics", {
        method: id ? "PATCH" : "POST",
        body: payload,
      });
      closeModal("topic-modal");
      showToast(id ? "Topic updated." : "Custom topic added!", "success");
      await loadCurriculum();
    } catch (err) {
      setFieldError(topicForm, err.field, err.message);
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // Delegated click & change handlers for courses, subjects, topics, and progress
  document.addEventListener("click", async (e) => {
    const editCourseId = e.target.getAttribute("data-edit-course");
    if (editCourseId) {
      const course = allCourses.find((c) => c.id === parseInt(editCourseId, 10));
      if (!course) return;
      clearFormErrors(courseForm);
      courseForm.course_id.value = course.id;
      courseForm.title.value = course.title;
      courseForm.educational_stream.value = course.educational_stream;
      courseForm.difficulty_level.value = course.difficulty_level;
      courseForm.learning_goal.value = course.learning_goal || "";
      courseForm.description.value = course.description || "";
      courseForm.accent_color.value = course.accent_color || "#6366f1";
      document.getElementById("course-modal-title").textContent = "Edit Custom Course";
      openModal("course-modal");
    }

    const delCourseId = e.target.getAttribute("data-delete-course");
    if (delCourseId && confirm("Delete this custom course? Linked subjects will remain standalone.")) {
      try {
        await apiFetch(`/api/courses/${delCourseId}`, { method: "DELETE" });
        showToast("Course deleted.", "success");
        loadCurriculum();
      } catch (err) {
        showToast(err.message, "error");
      }
    }

    const editSubjId = e.target.getAttribute("data-edit-subject");
    if (editSubjId) {
      const subj = allSubjects.find((s) => s.id === parseInt(editSubjId, 10));
      if (!subj) return;
      clearFormErrors(subjectForm);
      subjectForm.subject_id.value = subj.id;
      subjectForm.name.value = subj.name;
      subjectForm.category.value = subj.category;
      subjectForm.course_id.value = subj.course_id || "";
      subjectForm.difficulty_level.value = subj.difficulty_level;
      subjectForm.accent_color.value = subj.accent_color || "#6366f1";
      subjectForm.description.value = subj.description;
      document.getElementById("subject-modal-title").textContent = "Edit Custom Subject";
      openModal("subject-modal");
    }

    const delSubjId = e.target.getAttribute("data-delete-subject");
    if (delSubjId && confirm("Delete this custom subject and its topics?")) {
      try {
        await apiFetch(`/api/subjects/${delSubjId}`, { method: "DELETE" });
        showToast("Subject deleted.", "success");
        loadCurriculum();
      } catch (err) {
        showToast(err.message, "error");
      }
    }

    const addTopicSubjId = e.target.getAttribute("data-add-topic");
    if (addTopicSubjId) {
      clearFormErrors(topicForm);
      topicForm.reset();
      topicForm.topic_id.value = "";
      topicForm.subject_id.value = addTopicSubjId;
      document.getElementById("topic-modal-title").textContent = "Add Custom Topic";
      openModal("topic-modal");
    }

    const editTopicId = e.target.getAttribute("data-edit-topic");
    if (editTopicId) {
      const sid = parseInt(e.target.getAttribute("data-subject-id"), 10);
      const subj = allSubjects.find((s) => s.id === sid);
      const topic = subj && (subj.topics || []).find((t) => t.id === parseInt(editTopicId, 10));
      if (!topic) return;
      clearFormErrors(topicForm);
      topicForm.topic_id.value = topic.id;
      topicForm.subject_id.value = sid;
      topicForm.title.value = topic.title;
      topicForm.difficulty.value = topic.difficulty;
      topicForm.estimated_minutes.value = topic.estimated_minutes;
      topicForm.description.value = topic.description;
      topicForm.key_concepts.value = (topic.key_concepts || []).join(", ");
      document.getElementById("topic-modal-title").textContent = "Edit Custom Topic";
      openModal("topic-modal");
    }

    const delTopicId = e.target.getAttribute("data-delete-topic");
    if (delTopicId && confirm("Delete this custom topic?")) {
      try {
        await apiFetch(`/api/topics/${delTopicId}`, { method: "DELETE" });
        showToast("Topic deleted.", "success");
        loadCurriculum();
      } catch (err) {
        showToast(err.message, "error");
      }
    }
  });

  document.addEventListener("change", async (e) => {
    const topicId = e.target.getAttribute("data-topic-status");
    if (!topicId) return;
    const status = e.target.value;
    try {
      const res = await apiFetch(`/api/topics/${topicId}/progress`, {
        method: "POST",
        body: {
          status,
          mastery_score: status === "completed" ? 85 : status === "in_progress" ? 45 : 0,
        },
      });
      const xp = res.data.xp_awarded || 0;
      const topXp = document.getElementById("topbar-xp");
      if (topXp) topXp.textContent = `${res.data.total_xp} XP`;
      showToast(
        xp > 0 ? `Topic completed! +${xp} XP earned.` : "Topic progress saved.",
        "success"
      );
      loadCurriculum();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  loadCurriculum();
});
