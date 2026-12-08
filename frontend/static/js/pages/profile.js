/* ==========================================================================
   LuminaAI Profile & Password Settings Controller
   ========================================================================== */

document.addEventListener("DOMContentLoaded", async () => {
  const {
    apiFetch,
    showToast,
    clearFormErrors,
    setFieldError,
    setButtonLoading,
    syncTopbarUser,
  } = window.LuminaUI;

  const profileForm = document.getElementById("profile-form");

  function populateProfile(user) {
    if (!user || !profileForm) return;
    profileForm.full_name.value = user.full_name || "";
    profileForm.educational_background.value = user.educational_background || "General";
    profileForm.learning_goal.value = user.learning_goal || "";
    profileForm.daily_study_hours.value = user.daily_study_hours ?? 2.0;
    profileForm.preferred_difficulty.value = user.preferred_difficulty || "intermediate";
    profileForm.avatar_color.value = user.avatar_color || "#6366f1";

    const uEl = document.getElementById("summary-username");
    const eEl = document.getElementById("summary-email");
    const xEl = document.getElementById("summary-xp");
    const sEl = document.getElementById("summary-streak");
    if (uEl) uEl.textContent = user.username || "";
    if (eEl) eEl.textContent = user.email || "";
    if (xEl) xEl.textContent = `${user.total_xp ?? 0} XP`;
    if (sEl) sEl.textContent = `${user.streak_days ?? 1} day(s)`;

    syncTopbarUser(user);
  }

  try {
    const res = await apiFetch("/api/profile");
    if (res && res.data && res.data.user) {
      populateProfile(res.data.user);
    }
  } catch (err) {
    showToast(err.message, "error", "Failed to load profile");
  }

  profileForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(profileForm);

    const payload = {
      full_name: profileForm.full_name.value.trim(),
      educational_background: profileForm.educational_background.value.trim(),
      learning_goal: profileForm.learning_goal.value.trim(),
      daily_study_hours: parseFloat(profileForm.daily_study_hours.value || "2.0"),
      preferred_difficulty: profileForm.preferred_difficulty.value,
      avatar_color: profileForm.avatar_color.value,
    };

    const btn = document.getElementById("save-profile-btn");
    setButtonLoading(btn, true);
    try {
      const res = await apiFetch("/api/profile", { method: "PATCH", body: payload });
      if (res && res.data && res.data.user) {
        populateProfile(res.data.user);
      }
      showToast("Profile and learning preferences saved!", "success");
    } catch (err) {
      setFieldError(profileForm, err.field, err.message);
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });

  const passwordForm = document.getElementById("password-form");
  passwordForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(passwordForm);

    const btn = document.getElementById("save-password-btn");
    setButtonLoading(btn, true);
    try {
      await apiFetch("/api/profile", {
        method: "PATCH",
        body: {
          current_password: passwordForm.current_password.value,
          new_password: passwordForm.new_password.value,
        },
      });
      passwordForm.reset();
      showToast("Password updated securely.", "success");
    } catch (err) {
      setFieldError(passwordForm, err.field || "new_password", err.message);
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });
});
