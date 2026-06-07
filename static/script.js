// FitForge — script.js (global utilities + dark/light mode)

document.addEventListener('DOMContentLoaded', () => {

  // ── 1. Dark / Light Mode Toggle ──────────────────────────────────────────
  const html      = document.documentElement;
  const toggleBtn = document.getElementById('themeToggle');
  const themeIcon = document.getElementById('themeIcon');
  const saved     = localStorage.getItem('ff_theme') || 'dark';

  function applyTheme(theme) {
    html.setAttribute('data-theme', theme);
    localStorage.setItem('ff_theme', theme);
    if (themeIcon) {
      themeIcon.className = theme === 'dark' ? 'bi bi-moon-fill' : 'bi bi-sun-fill';
    }
  }
  applyTheme(saved);

  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      const next = html.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(next);
    });
  }

  // ── 2. Password visibility toggle ────────────────────────────────────────
  document.querySelectorAll('.toggle-pw').forEach(btn => {
    btn.addEventListener('click', () => {
      const input = btn.closest('.input-group').querySelector('input');
      const icon  = btn.querySelector('i');
      if (!input) return;
      if (input.type === 'password') {
        input.type = 'text';
        icon.classList.replace('bi-eye-fill', 'bi-eye-slash-fill');
      } else {
        input.type = 'password';
        icon.classList.replace('bi-eye-slash-fill', 'bi-eye-fill');
      }
    });
  });

  // ── 3. Auto-dismiss flash alerts after 4 seconds ─────────────────────────
  document.querySelectorAll('.ff-alert').forEach(alert => {
    setTimeout(() => {
      try { bootstrap.Alert.getOrCreateInstance(alert).close(); } catch(e) {}
    }, 4000);
  });

});
