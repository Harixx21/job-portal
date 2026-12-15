document.addEventListener('DOMContentLoaded', () => {
  const list = document.querySelector('[data-question-list]');
  const template = document.querySelector('[data-question-template]');
  const addButton = document.querySelector('[data-add-question]');
  const totalForms = document.querySelector('#id_questions-TOTAL_FORMS');
  if (!list || !template || !addButton || !totalForms) return;

  addButton.addEventListener('click', () => {
    const index = Number(totalForms.value);
    const fragment = template.content.cloneNode(true);
    fragment.querySelectorAll('[name], [id], [for]').forEach((element) => {
      ['name', 'id', 'for'].forEach((attribute) => {
        const current = element.getAttribute(attribute);
        if (current) element.setAttribute(attribute, current.replaceAll('__prefix__', index));
      });
    });
    list.appendChild(fragment);
    totalForms.value = String(index + 1);
  });

  list.addEventListener('click', (event) => {
    const button = event.target.closest('[data-remove-question]');
    if (button) button.closest('[data-question]').remove();
  });

  list.addEventListener('change', (event) => {
    if (event.target.matches('input[type="checkbox"][name$="-DELETE"]')) {
      const fieldset = event.target.closest('[data-question]');
      fieldset.hidden = event.target.checked;
      fieldset.querySelectorAll('input, textarea, select').forEach((field) => {
        if (field !== event.target) field.disabled = event.target.checked;
      });
    }
  });
});
