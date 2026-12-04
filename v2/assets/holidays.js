(() => {
  const el = key => document.getElementById('hy-' + key);
  const {places, years, saved} = JSON.parse(el('data').textContent);
  const sides = ['a','b'];
  const pages = el('sheet').querySelectorAll('.hy-page');
  const fmt = options => new Intl.DateTimeFormat('en-CA', {...options, timeZone:'UTC'});
  const month = fmt({month:'long'}), weekday = fmt({weekday:'long'});
  const short = fmt({month:'short', day:'numeric'});
  let selected = '2026-02-16';

  for (const side of sides) {
    for (const [code, place] of Object.entries(places).sort((a,b) => a[1].name.localeCompare(b[1].name))) {
      el(side).add(new Option(place.name, code));
    }
  }
  for (const year of Object.keys(years)) el('year').add(new Option(year,year));
  el('year').value = '2026';
  el('a').value = 'BC';
  el('b').value = 'NS';
  el('saved').textContent = ', saved ' + saved;

  function render() {
    const codes = sides.map(side => el(side).value);
    const year = el('year').value, key = el('mode').value;
    const pairs = new Map();
    sides.forEach((side,i) => {
      const place = places[codes[i]], link = el('source-' + side);
      link.href = place.url;
      link.textContent = place.name + ' source';
      link.hidden = i === 1 && codes[0] === codes[1];
      for (const row of years[year]) {
        if (!row.places.includes(codes[i])) continue;
        if (!pairs.has(row[key])) pairs.set(row[key], [[],[]]);
        pairs.get(row[key])[i].push(row.name);
      }
    });
    const dates = [...pairs.keys()].sort();
    const shared = day => pairs.get(day).every(names => names.length);
    const counts = codes.map((code,i) => code + ' ' + dates.filter(day => pairs.get(day)[i].length).length);
    el('total').textContent = 'Dates in ' + year + '   ·   ' + counts.join('   ·   ') +
      '   ·   ' + dates.filter(shared).length + ' shared';
    el('ns').hidden = year !== '2026' || !codes.includes('NS');
    const visible = dates.filter(day => {
      const [a,b] = pairs.get(day);
      switch (el('filter').value) {
        case 'one': return !shared(day);
        case 'both': return shared(day);
        case 'different': return shared(day) && a.join() !== b.join();
        default: return true;
      }
    });
    el('empty').hidden = !!visible.length;
    el('sheet').hidden = !visible.length;
    const strip = el('days');
    strip.replaceChildren();
    if (!visible.length) return;

    function choose(day) {
      selected = day;
      const date = new Date(day + 'T12:00:00Z');
      pages.forEach((page,i) => {
        const labels = [places[codes[i]].name, weekday.format(date), date.getUTCDate(),
          month.format(date) + ' ' + year, pairs.get(day)[i].join(' / ') || 'No holiday listed'];
        labels.forEach((text,j) => page.children[j].textContent = text);
      });
      for (const button of strip.children) button.setAttribute('aria-pressed', button.value === day);
    }
    for (const day of visible) {
      const date = new Date(day + 'T12:00:00Z');
      const button = document.createElement('button');
      button.type = 'button';
      button.value = day;
      button.textContent = short.format(date);
      const labels = document.createElement('span');
      labels.textContent = codes.map((code,i) => pairs.get(day)[i].length ? code : '—').join(' · ');
      button.append(labels);
      button.setAttribute('aria-label', button.textContent + ', ' + pairs.get(day).map((names,i) =>
        places[codes[i]].name + ' ' + (names.join(' and ') || 'no entry')).join(', '));
      button.onclick = () => choose(day);
      strip.append(button);
    }
    choose(visible.includes(selected) ? selected : visible[0]);
  }
  for (const key of [...sides,'year','mode','filter']) el(key).onchange = render;
  render();
  el('example').hidden = true;
  el('play').hidden = false;
})();
