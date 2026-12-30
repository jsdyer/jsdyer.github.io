// The first comparison is ordinary HTML. All alternate views are local, with no analytics or external requests.
for (const plate of document.querySelectorAll('[data-compare]')) {
  const controls = plate.querySelector('.actions');
  const result = plate.querySelector('.viz');
  const variants = [...plate.querySelectorAll('template[data-key]')];
  const filters = [...controls.querySelectorAll('select, .tabs')];
  function value(field) {
    return field.matches('select') ? field.value : field.querySelector('[aria-pressed="true"]').value;
  }
  function update() {
    const key = filters.map(value).join('|');
    const match = variants.find(t => t.dataset.key === key);
    if (match) result.replaceChildren(match.content.cloneNode(true));
  }
  for (const field of filters) {
    if (field.matches('select')) field.addEventListener('change',update);
    else {
      const buttons = [...field.querySelectorAll('button')];
      for (const button of buttons) button.addEventListener('click', () => {
        for (const b of buttons) b.setAttribute('aria-pressed', String(button === b));
        update();
      });
    }
  }
  controls.hidden = false;
  update();
}
