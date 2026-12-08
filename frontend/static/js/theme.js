/* ==========================================================================
   LuminaAI Theme Controller (Light / Dark Mode + localStorage Persistence)
   ========================================================================== */

(function () {
  const STORAGE_KEY = "lumina_theme";

  function getSavedTheme() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "light" || saved === "dark") {
        return saved;
      }
    } catch (_) {
      // Ignore storage errors in restricted environments
    }
    if (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches) {
      return "light";
    }
    return "dark";
  }

  function applyTheme(theme, persist = false) {
    const resolved = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", resolved);

    if (persist) {
      try {
        localStorage.setItem(STORAGE_KEY, resolved);
      } catch (_) {
        // Ignore storage errors
      }
    }

    document.querySelectorAll("[data-theme-label]").forEach((el) => {
      el.textContent = resolved === "dark" ? "Light Mode" : "Dark Mode";
    });
    document.querySelectorAll("[data-theme-icon]").forEach((el) => {
      el.innerHTML =
        resolved === "dark"
          ? '<circle cx="12" cy="12" r="5"></circle><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"></path>'
          : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>';
    });

    window.dispatchEvent(new CustomEvent("themechange", { detail: { theme: resolved } }));
  }

  // Apply immediately to avoid flash of unstyled theme
  applyTheme(getSavedTheme(), false);

  document.addEventListener("DOMContentLoaded", () => {
    applyTheme(document.documentElement.getAttribute("data-theme") || getSavedTheme(), false);

    document.querySelectorAll(".theme-toggle-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme") || "dark";
        const next = current === "dark" ? "light" : "dark";
        applyTheme(next, true);
      });
    });
  });

  window.LuminaTheme = {
    getTheme: () => document.documentElement.getAttribute("data-theme") || "dark",
    setTheme: (theme) => applyTheme(theme, true),
  };
})();
