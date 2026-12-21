// The HTML carries the full comparison and tables, even with scripts disabled.
for (const group of document.querySelectorAll('[data-views]')) {
  const choices = [...group.querySelectorAll('[data-choice]')];
  const select = group.querySelector('select');
  for (const [i, item] of choices.entries()) {
    select.add(new Option(item.dataset.choice, i));
  }
  function show() {
    choices.forEach((item, i) => { item.hidden = i !== select.selectedIndex; });
  }
  select.addEventListener('change', show);
  show();
  select.closest('label').hidden = false;
}
