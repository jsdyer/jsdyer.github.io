(() => {
  const form = document.querySelector('form[role=search]');
  const rows = [...document.querySelectorAll('#dates section')];
  const clean = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
  const keys = rows.map(row => clean(row.id + ' ' + row.textContent));
  function filter() {
    const terms = clean(form.querySelector('input').value.trim()).split(/\s+/);
    let count = 0;
    rows.forEach((row, i) => {
      row.hidden = !terms.every(term => keys[i].includes(term));
      if (!row.hidden) count++;
    });
    form.querySelector('output').textContent = count ? count + (count === 1 ? ' tool' : ' tools') : 'No matches. Try a shorter name.';
  }
  form.hidden = false;
  form.addEventListener('input', filter);
  form.addEventListener('submit', e => e.preventDefault());
  window.addEventListener('pageshow', filter);
  filter();
})();
