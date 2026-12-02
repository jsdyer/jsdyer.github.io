(() => {
  const controls = document.querySelector('#route-filters');
  const rows = Array.from(document.querySelectorAll('#route-groups tr'));
  const fields = ['day', 'network', 'evidence'];
  const params = new URLSearchParams(location.search);

  for (const [index, name] of fields.entries()) {
    const choices = new Map(rows.map(row => [row.dataset[name], row.cells[index].textContent]));
    const field = controls.elements[name];
    for (const [value, label] of choices) field.add(new Option(label, value));
    if (choices.has(params.get(name))) field.value = params.get(name);
  }

  function filter(updateLink) {
    let groups = 0, traces = 0;
    for (const row of rows) {
      row.hidden = fields.some(name => controls.elements[name].value && controls.elements[name].value !== row.dataset[name]);
      if (!row.hidden) {
        groups++;
        traces += Number(row.dataset.traces);
      }
    }
    document.querySelector('#group-status').textContent = `${traces} ${traces === 1 ? 'trace' : 'traces'} in ${groups} ${groups === 1 ? 'group' : 'groups'}.`;
    if (updateLink) {
      const url = new URL(location.href);
      for (const name of fields) {
        if (controls.elements[name].value) url.searchParams.set(name, controls.elements[name].value);
        else url.searchParams.delete(name);
      }
      history.replaceState(null, '', url);
    }
  }

  controls.addEventListener('change', () => filter(true));
  controls.addEventListener('reset', event => {
    event.preventDefault();
    for (const name of fields) controls.elements[name].value = '';
    filter(true);
  });
  controls.hidden = false;
  filter(false);
})();
