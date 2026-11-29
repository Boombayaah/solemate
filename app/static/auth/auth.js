document.addEventListener("DOMContentLoaded", () => {
  const loginForm = $("#login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const d = await api("/api/auth/login", {
          method: "POST",
          body: formData(loginForm),
          skipAuthRedirect: true,
        });
        localStorage.setItem("sm_token", d.access_token);
        localStorage.setItem("sm_user", JSON.stringify(d.user));
        window.location.href = d.user.role === "admin" ? "/admin/dashboard" : "/dashboard";
      } catch (err) {
        msg(err.message);
      }
    });
  }

  const signupForm = $("#signup-form");
  if (signupForm) {
    signupForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = formData(signupForm);
      payload.age = Number(payload.age);
      try {
        await api("/api/auth/register", {
          method: "POST",
          body: payload,
          skipAuthRedirect: true,
        });
        msg("Pendaftaran berhasil. Mengarahkan ke halaman masuk...");
        setTimeout(() => {
          window.location.href = "/login";
        }, 900);
      } catch (err) {
        msg(err.message);
      }
    });
  }
});
