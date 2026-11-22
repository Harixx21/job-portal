document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-filter-toggle]').forEach((button) => {
    button.addEventListener('click', () => document.querySelector('[data-filter-panel]')?.classList.toggle('is-open'));
  });

  const results = document.querySelector('[data-job-results]');
  if (!results) return;

  document.querySelectorAll('[data-job-view]').forEach((button) => {
    button.addEventListener('click', () => {
      const isList = button.dataset.jobView === 'list';
      results.classList.toggle('is-list-view', isList);
      document.querySelectorAll('[data-job-view]').forEach((viewButton) => {
        viewButton.setAttribute('aria-pressed', String(viewButton === button));
      });
    });
  });
});
