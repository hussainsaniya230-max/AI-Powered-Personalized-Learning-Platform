/* ==========================================================================
   LuminaAI Auth Pages Controller (Login & Registration)
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const { apiFetch, showToast, clearFormErrors, setFieldError, setButtonLoading } = window.LuminaUI;

  const loginForm = document.getElementById("login-form");

  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      clearFormErrors(loginForm);

      const identifier = loginForm.identifier.value.trim();
      const password = loginForm.password.value;
      let valid = true;

      if (!identifier) {
        setFieldError(loginForm, "identifier", "Please enter your email or username.");
        valid = false;
      }
      if (!password) {
        setFieldError(loginForm, "password", "Please enter your password.");
        valid = false;
      }
      if (!valid) return;

      const submitBtn = document.getElementById("login-submit-btn");
      setButtonLoading(submitBtn, true);

      try {
        await apiFetch("/api/auth/login", {
          method: "POST",
          body: { identifier, password },
        });
        showToast("Welcome back! Loading your workspace...", "success");
        window.location.href = "/dashboard";
      } catch (err) {
        setFieldError(loginForm, err.field, err.message);
        showToast(err.message, "error", "Login Failed");
        setButtonLoading(submitBtn, false);
      }
    });
  }

  const regForm = document.getElementById("register-form");
  if (regForm) {
    regForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      clearFormErrors(regForm);

      const payload = {
        full_name: regForm.full_name.value.trim(),
        username: regForm.username.value.trim(),
        email: regForm.email.value.trim(),
        password: regForm.password.value,
        educational_background: regForm.educational_background.value.trim() || "General",
        daily_study_hours: parseFloat(regForm.daily_study_hours.value || "2.0"),
        preferred_difficulty: regForm.preferred_difficulty.value,
        learning_goal:
          regForm.learning_goal.value.trim() ||
          "Master core concepts and build steady study habits",
      };

      let valid = true;
      if (payload.full_name.length < 2) {
        setFieldError(regForm, "full_name", "Full name must be at least 2 characters.");
        valid = false;
      }
      if (!/^[A-Za-z0-9_]{3,40}$/.test(payload.username)) {
        setFieldError(
          regForm,
          "username",
          "Use 3-40 letters, numbers, or underscores."
        );
        valid = false;
      }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email)) {
        setFieldError(regForm, "email", "Enter a valid email address.");
        valid = false;
      }
      if (payload.password.length < 6) {
        setFieldError(regForm, "password", "Password must be at least 6 characters.");
        valid = false;
      }
      if (!valid) return;

      const submitBtn = document.getElementById("register-submit-btn");
      setButtonLoading(submitBtn, true);

      try {
        await apiFetch("/api/auth/register", {
          method: "POST",
          body: payload,
        });
        showToast("Account created! Personalizing your dashboard...", "success");
        window.location.href = "/dashboard";
      } catch (err) {
        setFieldError(regForm, err.field, err.message);
        showToast(err.message, "error", "Registration Failed");
        setButtonLoading(submitBtn, false);
      }
    });
  }
});
