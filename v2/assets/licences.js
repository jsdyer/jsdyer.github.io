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
    const profile = 'https://coolcode.ca/gamblingregulatorwatch/regulators/' + field.value + '/';
    ref('records').textContent = isTobique ? 'Tobique expiry calendar' : 'See entries for ' + year;
    ref('records').href = profile + (isTobique ? '#calendar-title' : '#register-year-' + year);
    ref('months').hidden = !isTobique;
    if (isTobique) {
      ref('month-label').textContent = 'Trace the ' + year + ' total by month';
      const links = Object.entries(record.months).filter(([month]) => month.slice(0,4) === year)
        .map(([month,total]) => {
          const link = document.createElement('a');
          link.href = profile + '#expiry-' + month;
          const name = new Date(month + '-01T12:00:00Z').toLocaleString('en-CA',{month:'short',timeZone:'UTC'});
          link.textContent = name + ' · ' + total;
          return link;
        });
      ref('month-links').replaceChildren(...links);
    }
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
    const methods = {
      tobique:'Each bar counts licence entries by the year in Tobique’s “License Expiration Date” column. A holder with two licence classes can contribute two rows.',
      cga:'Each bar counts numbered licence entries by the year in the register’s “Expires” column. Entries without a published expiry stay out of the bars.',
      ksa:'Each bar counts permission rows by the year in the register’s license_end_date field. A provider can appear in several rows.'
    };
    ref('method').textContent = methods[field.value];
    ref('archive').hidden = !record.archive;
    if (record.archive) ref('archive').href = record.archive;
    ref('edition').hidden = record.original === record.source;
    ref('edition').href = record.original;
    ref('edition').textContent = field.value === 'cga' ? 'Original register PDF' : 'Original register data (JSON)';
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
