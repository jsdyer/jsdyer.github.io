// One row per exchange in the static source table. Match by ASN, even if names differ.
const id = name => document.getElementById('ix-' + name);
const sites = new Map([...id('data').rows].map(row => {
  const link = row.querySelector('a');
  return [row.dataset.id, {
    name:link.textContent, url:link.href, members:new Map(JSON.parse(row.dataset.members))
  }];
}));
const left = id('left'), right = id('right'), search = id('search');
const batch = 8;
let editing = false, selected = null, limit = batch, shared = [];
function node(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
function link(label, href) {
  const a = node('a', label);
  a.href = href;
  return a;
}
function address() {
  const url = new URL(location.href);
  url.search = new URLSearchParams({a:left.value, b:right.value});
  if (selected !== null) url.searchParams.set('asn', selected);
  url.hash = '';
  id('share').href = url;
  if (editing) history.replaceState(null, '', url);
}
function networkDetails(asn) {
  const panel = node('div', '');
  panel.id = 'ix-network-' + asn;
  panel.className = 'ix-network';
  const matches = [...sites.values()].filter(x => x.members.has(asn));
  panel.append(node('strong', 'AS' + asn + ' appears at ' + matches.length + ' exchanges'));
  const names = [...new Set(matches.map(x => x.members.get(asn)))];
  panel.append(node('p', names.join(' · ')));
  const day = document.querySelector('.ix-rack').dataset.day;
  const query = new URLSearchParams({network:'AS'+asn, to:day});
  panel.append(link('Map AS'+asn+' across Canada and compare port fees →', '/ix-ledger/?'+query+'#network'));
  const list = node('ul', '');
  for (const site of matches) {
    const url = new URL(site.url);
    url.searchParams.set('query', String(asn));
    const li = node('li', '');
    li.append(link(site.name, url));
    list.append(li);
  }
  panel.append(node('p', 'Check the listing in IX Ledger at any of these exchanges.'), list);
  return panel;
}
function cable(asn, name) {
  const button = node('button', '');
  button.className = 'ix-cable';
  button.setAttribute('aria-expanded', String(selected === asn));
  button.setAttribute('aria-controls', 'ix-network-' + asn);
  const label = node('span', '');
  label.append(node('b', 'AS' + asn), document.createTextNode(' ' + name));
  button.append(label);
  const panel = networkDetails(asn);
  panel.hidden = selected !== asn;
  button.onclick = () => {
    const former = id('cables').querySelector('[aria-expanded=true]');
    if (former) {
      former.setAttribute('aria-expanded', 'false');
      former.nextElementSibling.hidden = true;
    }
    selected = selected === asn ? null : asn;
    button.setAttribute('aria-expanded', String(selected === asn));
    panel.hidden = selected !== asn;
    address();
  };
  return [button, panel];
}
function drawCables() {
  const term = search.value.trim().toLowerCase();
  const matches = shared.filter(([asn, name]) =>
    ('as' + asn + ' ' + name + ' ' + sites.get(right.value).members.get(asn)).toLowerCase().includes(term));
  const shown = matches.slice(0, limit);
  id('count').textContent = matches.length ? shown.length + ' of ' + matches.length + ' matching cables' : 'No matching names or numbers.';
  id('cables').replaceChildren(...shown.flatMap(([asn, name]) => cable(asn, name)));
  id('more').hidden = shown.length === matches.length;
}
function selectPair(a, b, asn = null) {
  left.value = a;
  right.value = b;
  for (const [select, other] of [[left,b],[right,a]]) {
    for (const option of select.options) option.disabled = option.value === other;
  }
  const x = sites.get(a), y = sites.get(b);
  shared = [...x.members].filter(([n]) => y.members.has(n)).sort(([a], [b]) => a - b);
  const common = shared.length;
  const counts = [x.members.size - common, common, y.members.size - common];
  const total = counts.reduce((sum, n) => sum + n, 0);
  for (const [key, site, count] of [['a',x,counts[0]], ['b',y,counts[2]]]) {
    id(key).href = site.url;
    id(key).replaceChildren(node('b', count), document.createTextNode(site.name + ' only'));
  }
  id('both').replaceChildren(node('b', common), document.createTextNode('At both'));
  document.querySelectorAll('.ix-meter i').forEach((el, i) => {
    el.style.width = (total ? 100 * counts[i] / total : 0) + '%';
  });
  id('union').textContent = total + ' distinct network numbers across these two lists.' +
    (common ? ' Select a cable to trace one number.' : ' No shared listings in this snapshot. Try another pair.');
  id('tools').hidden = common <= batch;
  id('board').hidden = !common;
  search.value = '';
  const pos = shared.findIndex(([n]) => n === asn);
  selected = pos < 0 ? null : asn;
  limit = Math.max(batch, Math.ceil((pos + 1) / batch) * batch);
  drawCables();
  address();
}
function restore() {
  const q = new URLSearchParams(location.search);
  const a = q.get('a'), b = q.get('b');
  editing = false;
  if (sites.has(a) && sites.has(b) && a !== b) selectPair(a, b, Number(q.get('asn')));
  else selectPair('863', '906');
  editing = true;
}
for (const select of [left,right]) select.onchange = () => selectPair(left.value, right.value);
for (const button of document.querySelectorAll('[data-pair]')) {
  button.onclick = () => selectPair(...button.dataset.pair.split(','));
}
search.oninput = () => {
  selected = null;
  limit = batch;
  drawCables();
  address();
};
id('more').onclick = () => {
  const first = limit;
  limit += batch;
  drawCables();
  id('cables').querySelectorAll('button')[first].focus();
};
id('presets').open = matchMedia('(min-width: 850px)').matches;
restore();
window.addEventListener('popstate', restore);
id('static').hidden = true;
id('controls').hidden = id('live').hidden = false;
if (selected !== null && !location.hash) id('network-' + selected).previousElementSibling.scrollIntoView({block:'center'});
