document.addEventListener('DOMContentLoaded', () => {
  const navbar = document.querySelector('[data-navbar]');
  const onScroll = () => navbar?.classList.toggle('is-scrolled', window.scrollY > 8);
  onScroll();
  window.addEventListener('scroll', onScroll, { passive: true });

  document.querySelectorAll('form').forEach((form) => {
    if (form.hasAttribute('data-auth-submit')) return;
    form.addEventListener('submit', () => {
      const button = form.querySelector('button[type="submit"], button:not([type])');
      if (button) {
        button.dataset.originalText = button.innerHTML;
        button.innerHTML = '<span class="d-inline-flex align-items-center justify-content-center gap-2"><span class="spinner-border spinner-border-sm" aria-hidden="true"></span><span>Working...</span></span>';
      }
    });
  });
});
