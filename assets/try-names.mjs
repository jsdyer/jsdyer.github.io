// The examples travel with the page. Other lookups request one of Name Waves'
// 256 published files using the same partition rule as its refresh script.
const el = key => document.getElementById('nw-' + key);
const saved = JSON.parse(el('data').textContent);
const format = n => n.toLocaleString('en-CA');
const own = (obj, key) => Object.hasOwn(obj, key) ? obj[key] : undefined;
const recordURL = ({name, area, sex}) => '/namewaves/?' + new URLSearchParams({name, area, sex});
const fileCache = new Map();
let active, generation = 0;

async function read(path) {
  if (!fileCache.has(path)) {
    const request = fetch('/namewaves/' + path, {credentials: 'omit', referrerPolicy: 'no-referrer'})
      .then(response => {
        if (!response.ok) throw new Error('Unavailable file');
        return response.json();
      }).catch(error => { fileCache.delete(path); throw error; });
    fileCache.set(path, request);
  }
  return fileCache.get(path);
}

async function load(key) {
  const example = own(saved.examples, key);
  if (example) return {
    ...saved, series: example.series,
    input: 'https://github.com/jsdyer/namewaves/blob/' + saved.revision + '/' + example.path
  };
  const digest = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(key));
  const path = 'data/names/' + new Uint8Array(digest)[0].toString(16).padStart(2, '0') + '.json';
  const [part, index, config] = await Promise.all([read(path), read('data/index.json'), read('config.json')]);
  return {
    series: own(part, key) || {}, coverage: index.coverage, sources: config.sources,
    checked: index.checked_at.slice(0, 10), input: '/namewaves/' + path
  };
}

function resetShare() {
  el('link').hidden = true;
  el('message').textContent = '';
}

function currentLink() {
  const {name, area, sex, checked} = active;
  const url = new URL(location.pathname, location.origin);
  url.hash = new URLSearchParams({name, area, sex, year: el('year').value, checked});
  return url.href;
}

function missingLabel(row, area) {
  if (row?.[3] === '<5') return 'Fewer than 5';
  if (Array.isArray(row?.[3])) return 'Conflicting counts';
  return area === 'nova-scotia' ? 'No top 20 listing' : 'No published count';
}

function showYear() {
  resetShare();
  const {rows, peak, kind, start, peaks, years, area} = active;
  const year = Number(el('year').value);
  const [, count, rank, detail] = rows.get(year) || [];
  el('stamp').textContent = year;
  el('prev').disabled = year <= years[0];
  el('next').disabled = year >= years.at(-1);
  el('chart').querySelector('.nw-selected')?.classList.remove('nw-selected');
  el('chart').children[year - start].classList.add('nw-selected');
  let line, comparison;
  if (Number.isInteger(count)) {
    line = format(count) + ' ' + (count === 1 ? kind[0] : kind[1]) + ' in ' + year;
    const distance = Math.min(...peaks.map(y => Math.abs(year - y)));
    const closest = peaks.find(y => Math.abs(year - y) === distance);
    comparison = count === peak ? (peaks.length > 1 ? 'This year tied for the highest count.' : 'This was the highest count.') :
      format(peak - count) + ' below the peak. The nearest peak was ' + distance +
      (distance === 1 ? ' year ' : ' years ') + (closest < year ? 'earlier' : 'later') + ', in ' + closest + '.';
    if (Number.isInteger(rank)) comparison += ' Rank ' + format(rank) + ' in this series that year.';
  } else {
    line = missingLabel(rows.get(year), area) + ' in ' + year;
    comparison = Array.isArray(detail) ? 'The source gives ' + detail.join(' and ') + '. This year is excluded from the peak.' :
      detail === '<5' ? 'The exact count is withheld.' :
      area === 'nova-scotia' ? 'Babies could still have received this name. The province gives no count for names missing from its list.' :
      'The source gives no exact count for this spelling. See the publication rules below.';
  }
  el('year').setAttribute('aria-valuetext', line);
  el('number').textContent = line;
  el('comparison').textContent = comparison;
  el('print-url').textContent = currentLink().replace(location.origin, 'https://coolcode.ca');
}

function draw(state, year) {
  const {start, end, rows, peak, peaks, sex, name, area, input, checked, source} = state;
  const chart = el('chart');
  chart.replaceChildren();
  for (let y = start; y <= end; y++) {
    const bar = document.createElement('i');
    const count = rows.get(y)?.[1];
    bar.title = y + ' · ' + (Number.isInteger(count) ? format(count) : missingLabel(rows.get(y), area));
    if (Number.isInteger(count)) bar.style.height = (100 * count / peak) + '%';
    else bar.className = 'nw-gap';
    chart.append(bar);
  }
  el('title').textContent = name;
  el('place').textContent = source.label + ' · ' + (sex === 'F' ? 'Female' : 'Male') + ' series';
  el('period').textContent = start + '–' + end;
  el('start').textContent = start;
  el('end').textContent = end;
  const n = state.years.length, last = state.years.at(-1);
  const latest = 'The latest ' + (area === 'nova-scotia' ? 'listing' : 'count') + ' was ' + format(rows.get(last)[1]) + ' in ' + last + '.';
  el('coverage').textContent = (area === 'nova-scotia' ?
    'Nova Scotia publishes the top 20 names each year for each sex. ' + name + ' appears on ' + n + ' of ' + (end - start + 1) + ' annual lists. ' :
    name + ' has a comparable count in ' + n + ' of ' + (end - start + 1) + ' years. ') + latest;
  const nationalName = state.lookup.normalize('NFD').replace(/\p{M}/gu, '');
  el('national').hidden = area === 'canada' || (nationalName === state.lookup &&
    !state.series['canada/' + sex]?.some(row => Number.isInteger(row[1])));
  el('national').href = recordURL({name: nationalName, area: 'canada', sex});
  el('summary').textContent = 'Highest published count · ' + format(peak) + ' in ' + peaks.join(', ');
  el('credit').textContent = source.creator + ' · Name Waves checked ' + checked + (state.lookup !== name.toUpperCase() ? ' · Listed as ' + state.lookup : '');
  el('note').textContent = source.note;
  el('record').href = recordURL({...state, name: state.lookup});
  const alternate = (area === 'ontario' && sex === 'F') || (area === 'quebec' && sex === 'M');
  el('source').href = alternate ? source.also : source.url;
  el('source').textContent = source.source;
  el('license').href = source.licenseUrl;
  el('license').textContent = source.license;
  el('input').href = input;
  el('input').textContent = input.startsWith('/') ? 'Current Name Waves file' : 'Saved input on GitHub';
  Object.assign(el('year'), {min: start, max: end, value: year});
  active = state;
  showYear();
  el('result').hidden = false;
}

function problem(message, query) {
  const link = document.createElement('a');
  link.href = recordURL(query);
  link.textContent = 'Check this spelling in Name Waves';
  el('status').replaceChildren(message + ' ', link);
}

async function search(shared = null) {
  const ticket = ++generation;
  const query = {name: el('name').value.normalize('NFC').trim(), area: el('area').value, sex: el('sex').value};
  let key = query.name.toUpperCase();
  // Statistics Canada publishes names without accents. Keep other spellings distinct.
  if (query.area === 'canada') key = key.normalize('NFD').replace(/\p{M}/gu, '');
  el('result').hidden = true;
  el('status').textContent = 'Looking up the annual counts…';
  try {
    const data = await load(key);
    if (ticket !== generation) return;
    const id = query.area + '/' + query.sex;
    const list = data.series[id] || [];
    const counts = list.filter(row => Number.isInteger(row[1]));
    if (!counts.length) {
      const places = Object.keys(data.series).filter(k => data.series[k].some(row => Number.isInteger(row[1])))
        .map(k => data.sources.find(s => s.id === k.split('/')[0])?.label + (k.endsWith('/F') ? ' (female)' : ' (male)'));
      problem((query.area === 'nova-scotia' ?
        'This spelling does not appear on the annual Nova Scotia top 20 lists for this series. Other names can still have registrations. ' :
        'No comparable count for that spelling in this series. ') +
        (places.length ? 'Try ' + places.join(', ') + '.' : 'Check accents, initials or another spelling.'), query);
      return;
    }
    const peak = Math.max(...counts.map(row => row[1]));
    const peaks = counts.filter(row => row[1] === peak).map(row => row[0]);
    const [start, end] = data.coverage[id];
    const year = Number(shared?.get('year'));
    const source = data.sources.find(s => s.id === query.area);
    const kind = query.area === 'quebec' ? ['eligible child', 'eligible children'] : ['registration', 'registrations'];
    draw({...query, lookup: key, ...data, rows: new Map(list.map(row => [row[0], row])), peak, peaks, start, end, source, kind,
      years: counts.map(row => row[0]).sort((a, b) => a - b)},
      Number.isInteger(year) && year >= start && year <= end ? year : peaks[0]);
    const notes = [];
    if (query.name.toUpperCase() !== key) notes.push('Canada groups accented spellings under ' + key + '.');
    if (shared?.get('checked') && shared.get('checked') !== data.checked)
      notes.push('The available edition differs from the shared print. Check the date on the card.');
    if (shared?.has('year') && String(year) !== el('year').value)
      notes.push('The shared year is outside this series. Showing its peak.');
    el('status').textContent = notes.join(' ');
  } catch {
    if (ticket === generation) problem('The name files could not load. Retry, or choose a saved example.', query);
  }
}

function clearFragment() {
  if (location.hash) history.replaceState(null, '', location.pathname + location.search);
}
function choose({name, area, sex}) {
  el('name').value = name;
  el('area').value = area;
  el('sex').value = sex;
}
function openShared() {
  const params = new URLSearchParams(location.hash.slice(1));
  const [starter] = Object.values(saved.examples);
  const name = params.get('name')?.trim(), area = params.get('area'), sex = params.get('sex');
  if (name && name.length <= 100 && saved.sources.some(s => s.id === area) && ['F', 'M'].includes(sex)) {
    choose({name, area, sex});
    search(params);
  } else {
    choose({...starter, name: starter.label});
    search();
  }
}
el('form').addEventListener('submit', event => {
  event.preventDefault();
  clearFragment();
  search();
});
el('examples').addEventListener('click', event => {
  const example = saved.examples[event.target.dataset.nwExample];
  if (!example) return;
  choose({...example, name: example.label});
  clearFragment();
  search();
});
el('year').addEventListener('input', () => { clearFragment(); showYear(); });
el('chart').addEventListener('click', event => {
  const box = el('chart').getBoundingClientRect();
  const at = Math.floor((event.clientX - box.left) / box.width * (active.end - active.start + 1));
  el('year').value = active.start + at;
  clearFragment();
  showYear();
});
for (const direction of ['prev', 'next']) {
  el(direction).addEventListener('click', () => {
    const year = Number(el('year').value);
    el('year').value = direction === 'prev' ? active.years.filter(y => y < year).at(-1) : active.years.find(y => y > year);
    clearFragment();
    showYear();
    if (el(direction).disabled) el('year').focus();
  });
}
el('peak').addEventListener('click', () => {
  const current = Number(el('year').value);
  el('year').value = active.peaks.find(y => y > current) ?? active.peaks[0];
  clearFragment();
  showYear();
  el('year').focus();
});
el('print').addEventListener('click', () => window.print());
el('share').addEventListener('click', async () => {
  const link = currentLink();
  try {
    await navigator.clipboard.writeText(link);
    el('message').textContent = 'Link copied.';
  } catch {
    el('link').value = link;
    el('link').hidden = false;
    el('link').select();
    el('message').textContent = 'Copy the selected link.';
  }
});
for (const node of [el('form'), el('examples'), el('actions'), ...document.querySelectorAll('#nw .nw-controls')]) node.hidden = false;
window.addEventListener('hashchange', openShared);
openShared();
