document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-toast-close]').forEach((button) => {
    button.addEventListener('click', () => button.closest('.premium-toast')?.remove());
  });
});
