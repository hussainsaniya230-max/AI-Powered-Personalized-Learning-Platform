/* ==========================================================================
   LuminaAI Core UI Helpers, API Client, Modals, Validation & Toast Engine
   ========================================================================== */

(function () {
  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, type = "info", title = null) {
    const container = document.getElementById("toast-container");
    if (!container) return;

    const titles = {
      success: "Success",
      error: "Action Failed",
      warning: "Notice",
      info: "SkillNest",
    };

    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.setAttribute("role", "status");
    toast.innerHTML = `
      <div>
        <strong style="display:block;font-size:0.86rem;margin-bottom:0.15rem;">${escapeHtml(
          title || titles[type] || "Notice"
        )}</strong>
        <span style="font-size:0.84rem;color:var(--text-secondary);">${escapeHtml(message)}</span>
      </div>
      <button type="button" class="btn btn-ghost btn-sm" aria-label="Dismiss">&times;</button>
    `;

    const dismissBtn = toast.querySelector("button");
    dismissBtn.addEventListener("click", () => toast.remove());
    container.appendChild(toast);

    setTimeout(() => {
      if (toast.parentNode) {
        toast.style.opacity = "0";
        toast.style.transform = "translateX(20px)";
        toast.style.transition = "all 0.2s ease";
        setTimeout(() => toast.remove(), 220);
      }
    }, 4500);
  }

  async function apiFetch(url, options = {}) {
    const config = {
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      ...options,
    };
    if (config.body && typeof config.body !== "string") {
      config.body = JSON.stringify(config.body);
    }

    const response = await fetch(url, config);
    let payload = {};
    try {
      payload = await response.json();
    } catch (_) {
      payload = {};
    }

    if (response.status === 401 && !url.startsWith("/api/auth/")) {
      window.location.href = "/login";
      throw new Error("Session expired. Please sign in again.");
    }

    if (!response.ok || payload.status === "error") {
      const err = new Error(payload.error || `Request failed (${response.status})`);
      err.status = response.status;
      err.field = payload.field || null;
      throw err;
    }

    return payload;
  }

  function clearFormErrors(form) {
    if (!form) return;
    form.querySelectorAll(".is-invalid").forEach((el) => el.classList.remove("is-invalid"));
    form.querySelectorAll(".field-error").forEach((el) => {
      el.textContent = "";
    });
  }

  function setFieldError(form, fieldName, message) {
    if (!form || !fieldName) return false;
    const input = form.querySelector(`[name="${fieldName}"]`);
    const errBox = form.querySelector(`[data-error-for="${fieldName}"]`);
    if (input) input.classList.add("is-invalid");
    if (errBox) {
      errBox.textContent = message;
      return true;
    }
    return false;
  }

  function setButtonLoading(btn, isLoading) {
    if (!btn) return;
    btn.disabled = isLoading;
    btn.classList.toggle("is-loading", isLoading);
  }

  function openModal(id) {
    const modal = document.getElementById(id);
    if (!modal) return;
    modal.classList.add("open");
    document.body.style.overflow = "hidden";
  }

  function closeModal(id) {
    const modal = document.getElementById(id);
    if (!modal) return;
    modal.classList.remove("open");
    document.body.style.overflow = "";
  }

  function renderSkeletons(container, count = 3) {
    if (!container) return;
    container.innerHTML = Array.from({ length: count })
      .map(
        () => `
      <div class="glass-card">
        <div class="skeleton skeleton-title"></div>
        <div class="skeleton skeleton-line" style="width:90%;"></div>
        <div class="skeleton skeleton-line" style="width:70%;"></div>
      </div>`
      )
      .join("");
  }

  function methodBadge(method) {
    const m = (method || "").toLowerCase();
    if (m.includes("ml_") || m.includes("hybrid")) {
      const label = m.includes("hybrid")
        ? "ML + Rules"
        : m.includes("linear")
        ? "ML Regression"
        : m.includes("kmeans")
        ? "ML K-Means"
        : m.includes("logistic")
        ? "ML Classifier"
        : m.includes("tfidf")
        ? "ML TF-IDF"
        : "ML Model";
      return `<span class="badge badge-ml">${escapeHtml(label)}</span>`;
    }
    return `<span class="badge badge-rule">Rule-Based</span>`;
  }

  function syncTopbarUser(user) {
    if (!user) return;
    const name = user.full_name || user.username || "Student";
    const initial = name.trim().charAt(0).toUpperCase() || "S";
    const streakEl = document.getElementById("topbar-streak");
    const xpEl = document.getElementById("topbar-xp");
    const avatarEl = document.getElementById("topbar-avatar");
    const topNameEl = document.getElementById("topbar-user-name");
    const dropNameEl = document.getElementById("dropdown-user-name");
    const dropBgEl = document.getElementById("dropdown-user-bg");

    if (streakEl) streakEl.textContent = `${user.streak_days ?? 1}d streak`;
    if (xpEl) xpEl.textContent = `${user.total_xp ?? 0} XP`;
    if (avatarEl) {
      avatarEl.textContent = initial;
      if (user.avatar_color) avatarEl.style.background = user.avatar_color;
    }
    if (topNameEl) topNameEl.textContent = name;
    if (dropNameEl) dropNameEl.textContent = name;
    if (dropBgEl) dropBgEl.textContent = user.educational_background || "General";
  }

  function initShell() {
    // Mobile sidebar drawer
    const sidebar = document.getElementById("app-sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    const menuBtn = document.getElementById("mobile-menu-btn");

    const toggleSidebar = (open) => {
      if (!sidebar || !backdrop) return;
      sidebar.classList.toggle("open", open);
      backdrop.classList.toggle("open", open);
    };

    if (menuBtn) menuBtn.addEventListener("click", () => toggleSidebar(true));
    if (backdrop) backdrop.addEventListener("click", () => toggleSidebar(false));

    // User dropdown
    const userBtn = document.getElementById("user-menu-btn");
    const userMenu = document.getElementById("user-dropdown-menu");
    if (userBtn && userMenu) {
      userBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        userMenu.classList.toggle("open");
      });
      document.addEventListener("click", () => userMenu.classList.remove("open"));
    }

    // Modal close triggers
    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.getAttribute("data-close-modal")));
    });
    document.querySelectorAll(".modal-overlay").forEach((overlay) => {
      overlay.addEventListener("click", (e) => {
        if (e.target === overlay) closeModal(overlay.id);
      });
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".modal-overlay.open").forEach((m) => closeModal(m.id));
      }
    });

    // Logout action
    document.querySelectorAll("[data-action='logout']").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await apiFetch("/api/auth/logout", { method: "POST" });
          window.location.href = "/login";
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    // Keep authenticated topbar synchronized with active session API
    if (userBtn) {
      apiFetch("/api/auth/me")
        .then((res) => {
          if (res && res.data && res.data.user) {
            syncTopbarUser(res.data.user);
          }
        })
        .catch(() => {
          // Redirects on 401 inside apiFetch
        });
    }
  }

  document.addEventListener("DOMContentLoaded", initShell);

  window.LuminaUI = {
    escapeHtml,
    showToast,
    apiFetch,
    clearFormErrors,
    setFieldError,
    setButtonLoading,
    openModal,
    closeModal,
    renderSkeletons,
    methodBadge,
    syncTopbarUser,
  };
})();
