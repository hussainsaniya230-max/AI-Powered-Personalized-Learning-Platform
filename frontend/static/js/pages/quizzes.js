/* ==========================================================================
   LuminaAI Interactive Quizzes, Timed Runner & Attempt Review Controller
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

  const quizzesGrid = document.getElementById("quizzes-grid");
  const attemptsWrap = document.getElementById("attempts-table-wrap");
  const searchInput = document.getElementById("quiz-search");
  const subjectFilter = document.getElementById("quiz-subject-filter");
  const diffFilter = document.getElementById("quiz-diff-filter");

  let activeTimer = null;
  let activeQuiz = null;
  let selectedAnswers = {};
  let elapsedSeconds = 0;
  let subjectsCache = [];
  let generationCount = 0;

  function toggleCustomTopicInput() {
    const topicSelect = document.getElementById("ai-quiz-topic-select");
    const customGroup = document.getElementById("ai-quiz-custom-topic-group");
    const customInput = document.getElementById("ai-quiz-topic");
    if (!topicSelect || !customGroup || !customInput) return;

    const isCustom = topicSelect.value === "__custom__";
    customGroup.style.display = isCustom ? "block" : "none";
    if (!isCustom) {
      customInput.value = "";
    }
  }

  function updateTopicSuggestions() {
    const subjSelect = document.getElementById("custom-quiz-subject");
    const topicSelect = document.getElementById("ai-quiz-topic-select");
    if (!subjSelect || !topicSelect) return;

    const sid = parseInt(subjSelect.value, 10);
    const subj = subjectsCache.find((s) => s.id === sid);
    const allTopics = (subj && subj.topics) || [];
    const supportedTopics = allTopics.filter((t) => t.quiz_supported !== false);

    topicSelect.innerHTML =
      supportedTopics
        .map(
          (t) =>
            `<option value="${escapeHtml(t.title)}">${escapeHtml(t.title)} (${escapeHtml(
              t.difficulty
            )})</option>`
        )
        .join("") +
      `<option value="__custom__">+ Enter Custom Topic...</option>`;

    if (supportedTopics.length === 0) {
      topicSelect.value = "__custom__";
    }
    toggleCustomTopicInput();
  }

  async function loadSubjectsForFilters() {
    try {
      const res = await apiFetch("/api/subjects?include_topics=true");
      subjectsCache = res.data.subjects || [];
      const opts = subjectsCache
        .map((s) => `<option value="${s.id}">${escapeHtml(s.name)}</option>`)
        .join("");
      subjectFilter.innerHTML = `<option value="">All Subjects</option>${opts}`;
      const subjSelect = document.getElementById("custom-quiz-subject");
      const topicSelect = document.getElementById("ai-quiz-topic-select");
      subjSelect.innerHTML = opts;
      subjSelect.addEventListener("change", updateTopicSuggestions);
      if (topicSelect) {
        topicSelect.addEventListener("change", toggleCustomTopicInput);
      }
      updateTopicSuggestions();
    } catch (_) {
      // Handled by main fetch
    }
  }

  async function loadQuizzesAndAttempts() {
    renderSkeletons(quizzesGrid, 3);
    const params = new URLSearchParams();
    if (searchInput.value.trim()) params.set("search", searchInput.value.trim());
    if (subjectFilter.value) params.set("subject_id", subjectFilter.value);
    if (diffFilter.value) params.set("difficulty", diffFilter.value);

    try {
      const [qRes, aRes] = await Promise.all([
        apiFetch(`/api/quizzes?${params.toString()}`),
        apiFetch("/api/quizzes/attempts"),
      ]);
      renderQuizzes(qRes.data.quizzes || []);
      renderAttempts(aRes.data.attempts || []);
    } catch (err) {
      showToast(err.message, "error", "Failed to load quizzes");
    }
  }

  function renderQuizzes(quizzes) {
    if (!quizzes.length) {
      quizzesGrid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1;">
          <h3>No matching quizzes found</h3>
          <p>Try a different filter or create a custom quiz for your own subjects.</p>
        </div>`;
      return;
    }

    quizzesGrid.innerHTML = quizzes
      .map(
        (q) => `
      <div class="glass-card interactive">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.5rem;">
          <span class="badge badge-neutral">${escapeHtml(q.subject_name || "General")}</span>
          <span class="badge badge-${escapeHtml(q.difficulty)}">${escapeHtml(q.difficulty)}</span>
        </div>
        <h3 class="card-title" style="margin-bottom:0.35rem;">${escapeHtml(q.title)}</h3>
        <p class="card-subtitle" style="margin-bottom:0.9rem;">${escapeHtml(q.description)}</p>
        <div class="kpi-meta" style="margin-bottom:1rem;">
          ${q.question_count} questions &middot; ${q.time_limit_minutes} min &middot; Pass ${q.passing_score}%
          ${
            q.best_score !== null
              ? `<br><strong>Best Score: ${q.best_score}%</strong> (${q.attempt_count} attempt${
                  q.attempt_count === 1 ? "" : "s"
                })`
              : ""
          }
        </div>
        <button type="button" class="btn btn-primary" style="width:100%;" data-start-quiz="${q.id}">
          ${q.attempt_count > 0 ? "Retake Quiz" : "Start Quiz"}
        </button>
      </div>`
      )
      .join("");
  }

  function renderAttempts(attempts) {
    if (!attempts.length) {
      attemptsWrap.innerHTML = `<div class="empty-state"><h3>No quiz attempts yet</h3><p>Complete a quiz above to see your score history and detailed explanations.</p></div>`;
      return;
    }

    attemptsWrap.innerHTML = `
      <div class="data-table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Quiz</th><th>Subject</th><th>Score</th><th>Correct</th><th>XP</th><th>Status</th><th>Review</th></tr>
          </thead>
          <tbody>
            ${attempts
              .map(
                (a) => `
              <tr>
                <td><strong>${escapeHtml(a.quiz_title)}</strong></td>
                <td>${escapeHtml(a.subject_name || "-")}</td>
                <td><strong>${a.score_percentage}%</strong></td>
                <td>${a.correct_count} / ${a.total_questions}</td>
                <td>+${a.xp_earned} XP</td>
                <td><span class="badge badge-${a.passed ? "strong" : "weak"}">${
                  a.passed ? "Passed" : "Needs Review"
                }</span></td>
                <td><button type="button" class="btn btn-secondary btn-sm" data-review-attempt="${a.id}">Review</button></td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
  }

  function stopTimer() {
    if (activeTimer) {
      clearInterval(activeTimer);
      activeTimer = null;
    }
  }

  async function startQuiz(quizId) {
    stopTimer();
    try {
      const res = await apiFetch(`/api/quizzes/${quizId}`);
      activeQuiz = res.data.quiz;
      selectedAnswers = {};
      elapsedSeconds = 0;

      document.getElementById("runner-title").textContent = activeQuiz.title;
      document.getElementById("runner-meta").textContent = `${
        activeQuiz.subject_name || ""
      } · ${activeQuiz.question_count} questions · Pass ${activeQuiz.passing_score}%`;

      let remaining = activeQuiz.time_limit_minutes * 60;
      const timerEl = document.getElementById("runner-timer");
      const updateTimerText = () => {
        const mins = Math.floor(remaining / 60);
        const secs = remaining % 60;
        timerEl.textContent = `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
      };
      updateTimerText();

      activeTimer = setInterval(() => {
        elapsedSeconds += 1;
        if (remaining > 0) {
          remaining -= 1;
          updateTimerText();
        }
      }, 1000);

      renderQuizQuestions();
      openModal("quiz-runner-modal");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderQuizQuestions() {
    const body = document.getElementById("runner-body");
    const questions = activeQuiz.questions || [];
    const answeredCount = Object.keys(selectedAnswers).length;
    const pct = questions.length ? Math.round((answeredCount / questions.length) * 100) : 0;

    body.innerHTML = `
      <div>
        <div style="display:flex;justify-content:space-between;font-size:0.82rem;margin-bottom:0.35rem;">
          <span>Answered ${answeredCount} of ${questions.length}</span>
          <strong>${pct}%</strong>
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:${pct}%;"></div></div>
      </div>

      <div class="stack-md">
        ${questions
          .map(
            (q, idx) => `
          <div class="glass-card" style="padding:1.1rem;background:var(--bg-surface-strong);">
            <div style="font-weight:700;margin-bottom:0.75rem;">Q${idx + 1}. ${escapeHtml(
              q.question_text
            )}</div>
            <div class="stack-sm">
              ${["A", "B", "C", "D"]
                .map((optKey) => {
                  const isSel = selectedAnswers[String(q.id)] === optKey;
                  return `
                  <button
                    type="button"
                    class="quiz-option ${isSel ? "selected" : ""}"
                    data-pick-q="${q.id}"
                    data-pick-opt="${optKey}"
                  >
                    <span class="quiz-option-key">${optKey}</span>
                    <span>${escapeHtml(q.options[optKey])}</span>
                  </button>`;
                })
                .join("")}
            </div>
          </div>`
          )
          .join("")}
      </div>

      <div style="display:flex;justify-content:flex-end;gap:0.75rem;">
        <button type="button" class="btn btn-secondary" data-close-modal="quiz-runner-modal">Cancel</button>
        <button id="submit-quiz-btn" type="button" class="btn btn-primary">Submit Quiz</button>
      </div>
    `;

    body.querySelectorAll("[data-pick-q]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedAnswers[btn.getAttribute("data-pick-q")] = btn.getAttribute("data-pick-opt");
        renderQuizQuestions();
      });
    });

    body.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => {
        stopTimer();
        closeModal("quiz-runner-modal");
      });
    });

    document.getElementById("submit-quiz-btn").addEventListener("click", submitActiveQuiz);
  }

  async function submitActiveQuiz() {
    const questions = activeQuiz.questions || [];
    if (Object.keys(selectedAnswers).length < questions.length) {
      showToast("Please answer all questions before submitting.", "warning");
      return;
    }

    const submitBtn = document.getElementById("submit-quiz-btn");
    setButtonLoading(submitBtn, true);
    stopTimer();

    try {
      const res = await apiFetch(`/api/quizzes/${activeQuiz.id}/submit`, {
        method: "POST",
        body: {
          answers: selectedAnswers,
          time_taken_seconds: elapsedSeconds,
        },
      });
      const data = res.data;
      const topXp = document.getElementById("topbar-xp");
      if (topXp) topXp.textContent = `${data.total_xp} XP`;

      renderReviewInRunner(data.attempt, data.review, data.feedback);
      showToast(
        `Score: ${data.attempt.score_percentage}% (+${data.attempt.xp_earned} XP)`,
        data.attempt.passed ? "success" : "warning"
      );
      loadQuizzesAndAttempts();
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  }

  function renderReviewInRunner(attempt, review, feedback = null) {
    document.getElementById("runner-timer").textContent = `${attempt.score_percentage}%`;
    const body = document.getElementById("runner-body");
    body.innerHTML = `
      <div class="glass-card rainbow-border" style="background:var(--bg-surface-strong);">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;">
          <div>
            <h3 class="rainbow-text" style="font-size:1.5rem;">${attempt.score_percentage}% (${attempt.correct_count}/${attempt.total_questions})</h3>
            <p class="card-subtitle">${escapeHtml(
              feedback || "Review your answers and explanations below."
            )}</p>
          </div>
          <span class="badge badge-${attempt.passed ? "strong" : "weak"}">${
            attempt.passed ? `Passed · +${attempt.xp_earned} XP` : `Needs Review · +${attempt.xp_earned} XP`
          }</span>
        </div>
      </div>

      <div class="stack-sm">
        ${review
          .map(
            (item, idx) => `
          <div class="glass-card" style="padding:1rem;border-left:4px solid ${
            item.is_correct ? "var(--accent-emerald)" : "var(--accent-rose)"
          };">
            <div style="font-weight:700;margin-bottom:0.4rem;">Q${idx + 1}. ${escapeHtml(
              item.question_text
            )}</div>
            <div class="kpi-meta">
              Your Answer: <strong>${escapeHtml(item.selected_option || "-")}</strong> &middot;
              Correct Answer: <strong style="color:var(--accent-emerald);">${escapeHtml(
                item.correct_option
              )}</strong>
            </div>
            ${
              item.explanation
                ? `<p class="card-subtitle" style="margin-top:0.45rem;">${escapeHtml(
                    item.explanation
                  )}</p>`
                : ""
            }
          </div>`
          )
          .join("")}
      </div>
    `;
  }

  // AI Quiz Generator & Preview/Edit Builder
  const aiConfigForm = document.getElementById("ai-quiz-config-form");
  const createQuizForm = document.getElementById("create-quiz-form");
  const customQuestionsList = document.getElementById("custom-questions-list");
  const aiGenNotice = document.getElementById("ai-gen-notice");

  function autoResizeTextarea(el) {
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.max(44, el.scrollHeight)}px`;
  }

  function resizeAllPreviewTextareas() {
    createQuizForm.querySelectorAll(".auto-resize").forEach((ta) => autoResizeTextarea(ta));
  }

  function renumberPreviewQuestions() {
    Array.from(customQuestionsList.children).forEach((card, i) => {
      const titleEl = card.querySelector(".preview-question-number");
      if (titleEl) titleEl.textContent = `Question #${i + 1}`;
    });
  }

  function appendQuestionBlock(qData = null) {
    const idx = customQuestionsList.children.length + 1;
    const block = document.createElement("div");
    block.className = "quiz-preview-card";
    const sourceBadge =
      qData && qData.source_method
        ? window.LuminaUI.methodBadge(qData.source_method)
        : '<span class="badge badge-neutral">Manual Edit</span>';

    block.innerHTML = `
      <div class="quiz-preview-card-header">
        <div style="display:flex;align-items:center;gap:0.5rem;">
          <strong class="preview-question-number">Question #${idx}</strong>
          ${sourceBadge}
        </div>
        <button type="button" class="btn btn-ghost btn-sm remove-question-btn">Remove</button>
      </div>

      <div class="form-group">
        <label class="form-label">Question</label>
        <textarea rows="2" class="form-control quiz-preview-textarea auto-resize q-text" placeholder="Enter full question prompt..." required></textarea>
      </div>

      <div class="quiz-options-stack">
        ${[
          { key: "A", cls: "q-a" },
          { key: "B", cls: "q-b" },
          { key: "C", cls: "q-c" },
          { key: "D", cls: "q-d" },
        ]
          .map(
            (opt) => `
          <div class="quiz-option-field">
            <label class="form-label quiz-option-label-row">
              <span class="quiz-option-badge">${opt.key}</span>
              <span>Option ${opt.key}</span>
            </label>
            <textarea rows="1" class="form-control quiz-preview-textarea auto-resize ${opt.cls}" placeholder="Option ${opt.key} text..." required></textarea>
          </div>`
          )
          .join("")}
      </div>

      <div class="quiz-answer-explanation-grid">
        <div class="form-group">
          <label class="form-label">Correct Answer</label>
          <select class="form-control q-correct">
            <option value="A">Option A</option>
            <option value="B">Option B</option>
            <option value="C">Option C</option>
            <option value="D">Option D</option>
          </select>
        </div>
        <div class="form-group">
          <label class="form-label">Explanation</label>
          <textarea rows="2" class="form-control quiz-preview-textarea auto-resize q-exp" placeholder="Short explanation shown after quiz submission..."></textarea>
        </div>
      </div>
    `;

    if (qData) {
      block.querySelector(".q-text").value = qData.question_text || "";
      block.querySelector(".q-a").value = qData.option_a || "";
      block.querySelector(".q-b").value = qData.option_b || "";
      block.querySelector(".q-c").value = qData.option_c || "";
      block.querySelector(".q-d").value = qData.option_d || "";
      block.querySelector(".q-correct").value = (qData.correct_option || "A").toUpperCase();
      block.querySelector(".q-exp").value = qData.explanation || "";
    }

    block.querySelectorAll(".auto-resize").forEach((ta) => {
      ta.addEventListener("input", () => autoResizeTextarea(ta));
    });
    block.querySelector(".remove-question-btn").addEventListener("click", () => {
      block.remove();
      renumberPreviewQuestions();
    });

    customQuestionsList.appendChild(block);
    requestAnimationFrame(() => {
      block.querySelectorAll(".auto-resize").forEach((ta) => autoResizeTextarea(ta));
    });
  }

  async function runQuizGeneration(isRegenerate = false) {
    clearFormErrors(aiConfigForm);
    const subjectId = parseInt(aiConfigForm.subject_id.value, 10);
    const topicSelect = document.getElementById("ai-quiz-topic-select");
    const customInput = document.getElementById("ai-quiz-topic");
    const topicVal =
      topicSelect && topicSelect.value !== "__custom__"
        ? topicSelect.value.trim()
        : (customInput ? customInput.value.trim() : "");
    const difficultyVal = aiConfigForm.difficulty.value;
    const numQuestionsVal = parseInt(aiConfigForm.num_questions.value || "5", 10);

    if (!topicVal || topicVal.length < 2) {
      setFieldError(aiConfigForm, "topic", "Please select or enter a topic (min 2 chars).");
      return;
    }

    const excludeTexts = isRegenerate
      ? Array.from(customQuestionsList.querySelectorAll(".q-text"))
          .map((inp) => inp.value.trim())
          .filter(Boolean)
      : [];

    generationCount += 1;
    const triggerBtn = isRegenerate
      ? document.getElementById("regenerate-quiz-btn")
      : document.getElementById("generate-quiz-btn");
    setButtonLoading(triggerBtn, true);

    try {
      const res = await apiFetch("/api/quizzes/generate", {
        method: "POST",
        body: {
          subject_id: subjectId,
          topic: topicVal,
          difficulty: difficultyVal,
          num_questions: numQuestionsVal,
          exclude_question_texts: excludeTexts,
          variation_seed: generationCount,
        },
      });

      const { quiz_draft: draft, generation_metadata: meta } = res.data;

      aiGenNotice.style.display = "block";
      aiGenNotice.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.35rem;">
          <strong>${
            meta.llm_configured
              ? "External LLM Generation Active"
              : "Scikit-learn TF-IDF & Curriculum Synthesis"
          }</strong>
          <span class="badge ${meta.llm_configured ? "badge-ml" : "badge-rule"}">${escapeHtml(
        meta.mode_used
      )}</span>
        </div>
        <p class="card-subtitle">${escapeHtml(meta.honest_notice)}</p>
      `;

      createQuizForm.style.display = "flex";
      createQuizForm.subject_id.value = draft.subject_id;
      createQuizForm.topic_id.value = draft.topic_id || "";
      createQuizForm.difficulty.value = draft.difficulty;
      createQuizForm.title.value = draft.title;
      createQuizForm.description.value = draft.description;
      createQuizForm.time_limit_minutes.value = draft.time_limit_minutes;
      createQuizForm.passing_score.value = draft.passing_score;

      customQuestionsList.innerHTML = "";
      (draft.questions || []).forEach((q) => appendQuestionBlock(q));
      requestAnimationFrame(resizeAllPreviewTextareas);
      showToast(
        `Generated ${draft.questions.length} question(s) for preview.`,
        "success"
      );
    } catch (err) {
      setFieldError(aiConfigForm, err.field, err.message);
      aiGenNotice.style.display = "block";
      aiGenNotice.innerHTML = `
        <strong style="color:var(--accent-amber);">Generation Limitation</strong>
        <p class="card-subtitle" style="margin-top:0.25rem;">${escapeHtml(err.message)}</p>
      `;
      showToast(err.message, "warning", "Could Not Generate");
    } finally {
      setButtonLoading(triggerBtn, false);
    }
  }

  if (createQuizForm.description) {
    createQuizForm.description.addEventListener("input", () =>
      autoResizeTextarea(createQuizForm.description)
    );
  }
  window.addEventListener("resize", () => {
    if (createQuizForm.style.display !== "none") {
      resizeAllPreviewTextareas();
    }
  });

  document.getElementById("open-create-quiz-btn").addEventListener("click", () => {
    clearFormErrors(aiConfigForm);
    clearFormErrors(createQuizForm);
    aiConfigForm.reset();
    createQuizForm.reset();
    createQuizForm.style.display = "none";
    aiGenNotice.style.display = "none";
    customQuestionsList.innerHTML = "";
    updateTopicSuggestions();
    openModal("create-quiz-modal");
  });

  aiConfigForm.addEventListener("submit", (e) => {
    e.preventDefault();
    runQuizGeneration(false);
  });

  document.getElementById("regenerate-quiz-btn").addEventListener("click", () => {
    runQuizGeneration(true);
  });

  document.getElementById("add-question-block-btn").addEventListener("click", () => {
    appendQuestionBlock();
  });

  createQuizForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    clearFormErrors(form);

    const questions = Array.from(customQuestionsList.children).map((card) => ({
      question_text: card.querySelector(".q-text").value.trim(),
      option_a: card.querySelector(".q-a").value.trim(),
      option_b: card.querySelector(".q-b").value.trim(),
      option_c: card.querySelector(".q-c").value.trim(),
      option_d: card.querySelector(".q-d").value.trim(),
      correct_option: card.querySelector(".q-correct").value,
      explanation: card.querySelector(".q-exp").value.trim(),
    }));

    const btn = document.getElementById("save-custom-quiz-btn");
    setButtonLoading(btn, true);
    try {
      await apiFetch("/api/quizzes", {
        method: "POST",
        body: {
          subject_id: parseInt(form.subject_id.value, 10),
          topic_id: form.topic_id.value ? parseInt(form.topic_id.value, 10) : null,
          title: form.title.value.trim(),
          description: form.description.value.trim(),
          difficulty: form.difficulty.value,
          time_limit_minutes: parseInt(form.time_limit_minutes.value || "10", 10),
          passing_score: parseFloat(form.passing_score.value || "70"),
          questions,
        },
      });
      closeModal("create-quiz-modal");
      showToast("Generated quiz published to your assessments!", "success");
      loadQuizzesAndAttempts();
    } catch (err) {
      setFieldError(form, err.field, err.message);
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // Event delegation for quiz start & attempt review
  document.addEventListener("click", async (e) => {
    const quizId = e.target.getAttribute("data-start-quiz");
    if (quizId) startQuiz(quizId);

    const attemptId = e.target.getAttribute("data-review-attempt");
    if (attemptId) {
      stopTimer();
      try {
        const res = await apiFetch(`/api/quizzes/attempts/${attemptId}`);
        const { attempt, review } = res.data;
        document.getElementById("runner-title").textContent = attempt.quiz_title;
        document.getElementById("runner-meta").textContent = `Attempt Review · ${
          attempt.subject_name || ""
        }`;
        renderReviewInRunner(attempt, review);
        openModal("quiz-runner-modal");
      } catch (err) {
        showToast(err.message, "error");
      }
    }
  });

  // Stop quiz timer if modal closes via backdrop/ESC
  document.getElementById("quiz-runner-modal").addEventListener("click", (e) => {
    if (e.target.id === "quiz-runner-modal") stopTimer();
  });

  let searchDebounce;
  searchInput.addEventListener("input", () => {
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(loadQuizzesAndAttempts, 250);
  });
  subjectFilter.addEventListener("change", loadQuizzesAndAttempts);
  diffFilter.addEventListener("change", loadQuizzesAndAttempts);

  loadSubjectsForFilters().then(loadQuizzesAndAttempts);
});
