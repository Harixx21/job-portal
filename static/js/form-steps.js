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
      button.innerHTML = '<span class="d-inline-flex align-items-center justify-content-center gap-2"><span class="spinner-border spinner-border-sm" aria-hidden="true"></span><span>Please wait...</span></span>';
    });
  });
});
