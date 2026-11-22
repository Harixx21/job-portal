document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-step-form]').forEach((form) => {
    form.classList.add('step-ready');
  });
});
