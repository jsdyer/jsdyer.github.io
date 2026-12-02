(() => {
  const panel = document.getElementById('dd-licences');
  const records = JSON.parse(panel.querySelector('#v2-register-dates').textContent);
  const field = panel.querySelector('#rg-authority');
  const bars = panel.querySelector('#rg-bars');
  const formatter = new Intl.DateTimeFormat('en-CA', {month:'short', day:'numeric', year:'numeric', timeZone:'UTC'});
  const dated = date => formatter.format(new Date(date + 'T12:00:00Z'));
  const ref = key => panel.querySelector('#rg-' + key);

  for (const [slug, record] of Object.entries(records)) field.add(new Option(record.name, slug));

  function selectYear(year) {
    const record = records[field.value];
    const count = record.years[year];
    ref('year').textContent = year;
    ref('count').textContent = count.toLocaleString('en-CA') + (count === 1 ? ' entry' : ' entries');
    for (const button of bars.children) {
      button.setAttribute('aria-pressed', String(button.dataset.year === year));
    }
    const isTobique = field.value === 'tobique';
    ref('records').textContent = isTobique ? 'Tobique expiry calendar' : 'See entries for ' + year;
    ref('records').href = 'https://coolcode.ca/gamblingregulatorwatch/regulators/' + field.value + '/' +
      (isTobique ? '#calendar-title' : '#register-year-' + year);
  }

  function showRegister() {
    const record = records[field.value];
    const pairs = Object.entries(record.years);
    const maxCount = Math.max(...Object.values(record.years));
    const withDates = Object.values(record.years).reduce((a,b) => a + b, 0);
    ref('caption').textContent = record.name + ' · Published ' + record.field + ' dates by year';
    ref('coverage').textContent = withDates + ' of ' + record.total + ' entries give a date. ' +
      (record.edition ? 'Register dated ' + dated(record.edition) : 'Register checked ' + dated(record.observed)) +
      '. Past dates can appear here. Check the official register for current status.';
    ref('first').textContent = pairs[0][0];
    ref('last').textContent = pairs[pairs.length-1][0];
    ref('source').href = record.source;
    ref('source').textContent = record.name + ' gambling register';
    bars.replaceChildren();
    for (const [year,count] of pairs) {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.year = year;
      button.style.setProperty('--height', 100 * count / maxCount + '%');
      button.setAttribute('aria-label', year + ', ' + count + (count === 1 ? ' entry' : ' entries'));
      button.title = button.getAttribute('aria-label');
      button.addEventListener('click', () => selectYear(year));
      bars.append(button);
    }
    selectYear(pairs.find(([,count]) => count === maxCount)[0]);
  }
  field.addEventListener('change', showRegister);
  bars.addEventListener('keydown', event => {
    const button = event.target.closest('button');
    if (!button) return;
    const target = {ArrowLeft: button.previousElementSibling, ArrowRight: button.nextElementSibling,
                    Home: bars.firstElementChild, End: bars.lastElementChild}[event.key];
    if (target) {
      event.preventDefault();
      target.focus();
      selectYear(target.dataset.year);
    }
  });
  showRegister();
  ref('interactive').hidden = false;
  ref('static').hidden = true;
})();
