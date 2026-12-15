document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-step-form]').forEach((form) => {
    form.classList.add('step-ready');
  });
  document.querySelectorAll('[data-auth-submit]').forEach((form) => {
    form.addEventListener('submit', () => {
      const button = form.querySelector('button[type="submit"]');
      if (!button) return;
      button.disabled = true;
      button.setAttribute('aria-busy', 'true');
      const label = button.querySelector('span');
      if (label) label.textContent = 'Please wait...';
    });
  });
});
