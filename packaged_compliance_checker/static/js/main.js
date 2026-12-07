document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.getElementById("sidebarToggle");
  const sidebar = document.getElementById("sidebar");
  if (toggle && sidebar) {
    toggle.addEventListener("click", () => sidebar.classList.toggle("open"));
  }

  const password = document.getElementById("password");
  const passwordToggle = document.getElementById("togglePassword");
  if (password && passwordToggle) {
    passwordToggle.addEventListener("click", () => {
      password.type = password.type === "password" ? "text" : "password";
      passwordToggle.innerHTML = password.type === "password"
        ? '<i class="fa-solid fa-eye"></i>'
        : '<i class="fa-solid fa-eye-slash"></i>';
    });
  }

  const loginForm = document.getElementById("loginForm");
  if (loginForm) {
    loginForm.addEventListener("submit", (event) => {
      const username = loginForm.querySelector("[name=username]");
      const passwordInput = loginForm.querySelector("[name=password]");
      const error = document.getElementById("loginError");
      if (!username.value.trim() || !passwordInput.value) {
        event.preventDefault();
        error.textContent = "Please enter both username and password.";
      }
    });
  }
});
