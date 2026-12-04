(() => {
  const panel = document.querySelector('#dd-winterroads');
  if (!panel) return;
  const snapshot = JSON.parse(panel.querySelector('#wr-data').textContent);
  const select = panel.querySelector('#wr-season');
  const slider = panel.querySelector('#wr-day');
  const sections = [...panel.querySelectorAll('.wr-sections li')];
  const paths = [...panel.querySelectorAll('.wr-paths path')];
  const months = [...panel.querySelectorAll('.wr-months span')];
  const fullDate = new Intl.DateTimeFormat('en-US', {month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'});
  const shortDate = new Intl.DateTimeFormat('en-US', {month: 'short', day: 'numeric', timeZone: 'UTC'});
  const day = 86400000;
  const states = {before: 'Before opening', within: 'In season', after: 'Closed'};
  const jump = panel.querySelector('#wr-jump');
  function windowFor(rows) {
    if (!rows.every(row => row[2] === 'recorded')) return null;
    const start = Math.max(...rows.map(row => Date.parse(row[0])));
    const finish = Math.min(...rows.map(row => Date.parse(row[1])));
    return { start, finish, days: Math.max(0, (finish - start) / day) };
  }
  const lengths = Object.values(snapshot.seasons).map(windowFor).filter(Boolean)
    .map(value => value.days).sort((a, b) => a - b);
  const middle = Math.floor(lengths.length / 2);
  const median = (lengths[middle] + lengths[Math.floor((lengths.length - 1) / 2)]) / 2;
  let origin;
  let records;

  function updateDate() {
    const current = origin + Number(slider.value) * day;
    const date = fullDate.format(current);
    let count = 0;
    let unknown = 0;
    const descriptions = [];
    records.forEach(([opening, closing, status], i) => {
      const start = Date.parse(opening), end = Date.parse(closing);
      const state = status !== 'recorded' ? 'unknown' :
        current < start ? 'before' : current < end ? 'within' : 'after';
      if (state === 'within') count++;
      if (state === 'unknown') unknown++;
      const label = states[state] || (status === 'outside-season' ? 'Date conflict' : 'Dates unavailable');
      sections[i].dataset.state = paths[i].dataset.state = state;
      sections[i].querySelector('.wr-status').textContent = label;
      descriptions.push(sections[i].querySelector('a').textContent + ', ' + label.toLowerCase());
    });
    panel.querySelector('#wr-date').textContent = date;
    const tally = unknown ? count + ' of ' + (3 - unknown) + ' dated' : count + ' of 3';
    panel.querySelector('#wr-count').textContent = tally;
    const gaps = sections.filter(section => section.dataset.state !== 'within');
    let explanation = 'All three seasons lined up.';
    if (unknown) explanation = 'Some dates are uncertain this winter.';
    else if (gaps.length === 1) explanation = gaps[0].querySelector('a').textContent +
      (gaps[0].dataset.state === 'before' ? ' had yet to open.' : ' had already closed.');
    else if (gaps.length) explanation = 'The full route was outside its shared season.';
    panel.querySelector('#wr-gap').textContent = explanation;
    slider.setAttribute('aria-valuetext', date + ', ' + tally + ' sections in season. ' + explanation +
      (unknown ? ' ' + unknown + ' without usable dates' : ''));
    panel.querySelector('#wr-chart-desc').textContent = date + '. ' + descriptions.join('. ') + '.';
  }

  function selectWinter() {
    const previousDate = origin === undefined ? null : new Date(origin + Number(slider.value) * day);
    const year = Number(select.value);
    records = snapshot.seasons[year];
    origin = Date.UTC(year, 10, 1);
    const end = Date.UTC(year + 1, 3, 30);
    slider.max = (end - origin) / day;
    if (previousDate) {
      const month = previousDate.getUTCMonth();
      const calendarYear = month >= 10 ? year : year + 1;
      const lastInMonth = new Date(Date.UTC(calendarYear, month + 1, 0)).getUTCDate();
      const chosenDay = Math.min(previousDate.getUTCDate(), lastInMonth);
      slider.value = (Date.UTC(calendarYear, month, chosenDay) - origin) / day;
    }
    months.forEach((tick, i) => {
      tick.style.left = (100 * (Date.UTC(year, 10 + i, 1) - origin) / (end - origin)) + '%';
    });
    records.forEach(([opening, closing, status], i) => {
      const calendar = new URL('https://coolcode.ca/winterroadcalendar/');
      calendar.search = new URLSearchParams({season: year, type: 'Winter Roads', entry: snapshot.route_ids[i]});
      sections[i].querySelector('a').href = calendar.href;
      sections[i].querySelector('.wr-dates').textContent = status === 'recorded' ?
        shortDate.format(Date.parse(opening)) + ' – ' + shortDate.format(Date.parse(closing)) :
        status === 'outside-season' ? opening + ' – ' + closing : 'Unreported';
    });
    let overlap;
    const season = windowFor(records);
    const compare = panel.querySelector('#wr-compare');
    compare.hidden = !season;
    jump.hidden = !season?.days;
    if (season) {
      const {start, finish, days} = season;
      overlap = days ? 'The three sections shared a ' + days + '-day season, from ' +
        fullDate.format(start) + ' through ' + fullDate.format(finish - day) +
        '. The first closure was ' + fullDate.format(finish) + '.' :
        'There was no day when all three recorded seasons lined up.';
      const delta = days - median;
      const difference = delta === 0 ? 'That matches' : 'That’s ' + Math.abs(delta) +
        (Math.abs(delta) === 1 ? ' day ' : ' days ') + (delta > 0 ? 'longer' : 'shorter') + ' than';
      compare.textContent = difference + ' the median of ' + median + ' days across ' +
        lengths.length + ' winters with complete dates.';
      jump.onclick = () => {
        slider.value = (start - origin) / day;
        updateDate();
        slider.focus();
      };
    } else {
      overlap = records.some(record => record[2] === 'outside-season') ?
        'A source date conflict leaves the three-way overlap unknown this winter.' :
        'A missing interval leaves the three-way overlap unknown this winter.';
    }
    panel.querySelector('#wr-overlap').textContent = overlap;
    panel.querySelector('#wr-calendar').href = sections[0].querySelector('a').href;
    panel.querySelector('#wr-workbook').href = snapshot.workbook;
    panel.querySelector('#wr-source-season').textContent = year + '/' + String(year + 1).slice(-2);
    updateDate();
  }

  const defaultYear = select.value;
  select.replaceChildren(...Object.keys(snapshot.seasons).sort((a, b) => b - a).map(year =>
    new Option(year + '–' + String(Number(year) + 1).slice(-2), year)));
  if (Object.hasOwn(snapshot.seasons, defaultYear)) select.value = defaultYear;
  select.addEventListener('change', selectWinter);
  slider.addEventListener('input', updateDate);
  selectWinter();
  select.disabled = slider.disabled = false;
})();
