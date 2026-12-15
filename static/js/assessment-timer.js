document.addEventListener('DOMContentLoaded', () => {
  const timer = document.querySelector('[data-assessment-timer]');
  const form = document.querySelector('[data-assessment-form]');
  if (!timer || !form) return;

  const deadline = Number(timer.dataset.deadline) * 1000;
  const value = timer.querySelector('[data-timer-value]');
  const submitFlag = form.querySelector('[data-submit-flag]');
  const saveStatus = form.querySelector('[data-answer-save-status]');
  let submitted = false;
  let pendingSave = Promise.resolve();

  const submitForm = () => {
    pendingSave.finally(() => form.submit());
  };

  const updateTimer = () => {
    const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    const minutes = Math.floor(remaining / 60);
    const seconds = remaining % 60;
    value.textContent = `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    if (remaining === 0 && !submitted) {
      submitted = true;
      submitFlag.value = '1';
      submitForm();
    }
  };

  form.querySelectorAll('input[name="selected_option"]').forEach((input) => {
    input.addEventListener('change', () => {
      const body = new FormData(form);
      body.set('save_only', '1');
      saveStatus.textContent = 'Saving answer…';
      pendingSave = pendingSave.catch(() => {}).then(() => fetch(window.location.href, {
        method: 'POST',
        body,
        credentials: 'same-origin',
      })).then((response) => {
        if (!response.ok || response.redirected) {
          throw new Error('Answer could not be saved.');
        }
        saveStatus.textContent = 'Answer saved.';
      }).catch(() => {
        saveStatus.textContent = 'Answer could not be saved. Try selecting it again or use Save answer.';
      });
    });
  });

  form.querySelectorAll('[data-submit-assessment]').forEach((button) => {
    button.addEventListener('click', () => {
      if (window.confirm('Submit your test now? You will not be able to change your answers.')) {
        submitted = true;
        submitFlag.value = '1';
        submitForm();
      }
    });
  });

  updateTimer();
  window.setInterval(updateTimer, 1000);
});
