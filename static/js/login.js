document.addEventListener('DOMContentLoaded', () => {
  const form = document.querySelector('[data-login-form]');
  if (!form) return;

  const setActiveTab = () => {
    form.querySelectorAll('.role-tab').forEach((tab) => {
      const input = tab.querySelector('input');
      tab.classList.toggle('is-active', Boolean(input?.checked));
    });
  };

  form.querySelectorAll('input[name="selected_role"]').forEach((input) => {
    input.addEventListener('change', setActiveTab);
  });
  setActiveTab();
});
