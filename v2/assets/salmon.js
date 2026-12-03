(() => {
  const panel = document.getElementById('dd-salmon');
  const data = JSON.parse(panel.querySelector('#sl-data').textContent);
  const river = panel.querySelector('#sl-river');
  const year = panel.querySelector('#sl-year');
  const scales = [...panel.querySelectorAll('[data-sl-year]')];
  const number = new Intl.NumberFormat('en-CA');

  function band(value) {
    if (value === 'absent') return 'absent';
    if (value === null) return 'blank';
    if (value === 0) return 'zero';
    if (value < 10000) return 'low';
    if (value < 100000) return 'mid';
    if (value < 1000000) return 'high';
    return 'peak';
  }
  function reading(value) {
    if (value === 'absent') return 'No survey row';
    if (value === null) return 'Estimate blank';
    return number.format(value);
  }
  function displayYear() {
    const run = data.runs[river.value];
    const value = run.counts[Number(year.value) - data.first];
    const count = reading(value);
    for (const scale of scales) scale.classList.toggle('is-chosen', scale.dataset.slYear === year.value);
    panel.querySelector('#sl-date').textContent = year.value;
    panel.querySelector('#sl-count').textContent = count;
    panel.querySelector('#sl-kind').textContent = typeof value === 'number' ? 'estimated adult spawners' : '';
    const spoken = typeof value === 'number' ? count + ' estimated adult spawners' : count;
    year.setAttribute('aria-valuetext', year.value + ', ' + spoken);
    panel.querySelector('#sl-svg-title').textContent = run.name + ', ' + year.value + ', ' + spoken;
    const [population, waterbody] = river.value.split('-');
    panel.querySelector('#sl-row').textContent = 'Population ' + population + ' · waterbody ' +
      waterbody + ' · analysis year ' + year.value + '.';
    panel.querySelector('#sl-record').href = 'https://coolcode.ca/salmonlines/series/' +
      river.value + '/?year=' + year.value + '#survey-strips';
  }
  function displayRiver() {
    const values = data.runs[river.value].counts;
    for (const scale of scales) {
      const value = values[Number(scale.dataset.slYear) - data.first];
      scale.querySelector('path').setAttribute('class', 'sl-' + band(value));
      scale.querySelector('title').textContent = scale.dataset.slYear + ' · ' + reading(value);
    }
    const legend = [];
    if (values.includes(0)) legend.push('Hollow scales mark a reported zero.');
    if (values.includes(null)) legend.push('Hatching marks a blank estimate.');
    if (values.includes('absent')) legend.push('Dashed scales mark a year with no survey row.');
    panel.querySelector('#sl-gaps').textContent = legend.join(' ');
    displayYear();
  }
  panel.querySelector('#sl-scales').addEventListener('click', event => {
    const cell = event.target.closest('[data-sl-year]');
    if (!cell) return;
    year.value = cell.dataset.slYear;
    displayYear();
  });
  river.addEventListener('change', displayRiver);
  year.addEventListener('input', displayYear);
  river.disabled = year.disabled = false;
  displayRiver();
})();
