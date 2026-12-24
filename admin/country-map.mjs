import {outlines, sphere, grid} from './country-outlines.mjs';
import {filterLabel, modeOf} from './traffic-filter.mjs';
import {dailySummary} from './signals.mjs';

const number = n => n.toLocaleString('en-CA');
const count = n => Number.isSafeInteger(n) && n >= 0;
const bands = [
  [5, '5–9'], [10, '10–24'], [25, '25–99'], [100, '100–499'], [500, '500+']
];
const codes = new Set([...Object.keys(outlines).filter(code => code !== 'land'), 'BV','GI','UM']);
const names = typeof Intl.DisplayNames === 'function' ? new Intl.DisplayNames('en-CA',{type:'region'}) : null;
function share(n, measured) {
  const r = n / measured;
  if (r > 0 && r < .0005) return '<0.1%';
  if (r < 1 && r > .9995) return '>99.9%';
  return r.toLocaleString('en-CA',{style:'percent',maximumFractionDigits:1});
}

// Country totals are independent of tool, agent and ASN data. Never substitute
// an all-traffic daily report for a filtered or rolling selection.
export function countrySummary(m, mode = modeOf(m)) {
  if (!m || mode !== modeOf(m) || !filterLabel(mode) || !count(m.totalViews)) return null;
  let source = m.mapCountries;
  if (source === undefined && mode === 'all' && !m.hours) {
    source = dailySummary(m,'countries')?.rows.map(([code,views])=>({code,views}));
  }
  if (!Array.isArray(source) || source.length > codes.size + 2) return null;
  let measured = 0, other = 0, unknown = 0;
  const rows = [], seen = new Set();
  for (const row of source) {
    if (!row || !count(row.views) || !row.views || seen.has(row.code)) return null;
    const {code,views} = row;
    seen.add(code);
    measured += views;
    if (measured > m.totalViews) return null;
    if (code === 'unknown') unknown += views;
    else if (code === 'other') other += views;
    else if (!codes.has(code)) return null;
    else if (views < 5) other += views;
    else rows.push({code, views, name:names?.of(code) || code,
      level:bands.filter(([limit]) => views >= limit).length});
  }
  rows.sort((a,b) => b.views - a.views || a.name.localeCompare(b.name,'en-CA'));
  return {rows, measured, other, unknown};
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
function svg(tag, attrs) {
  const node = document.createElementNS('http://www.w3.org/2000/svg',tag);
  for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
  return node;
}

function atlas(report, unit) {
  const {rows, measured} = report;
  const frame = el('div','cm-atlas');
  const figure = el('div','cm-figure');
  const reading = el('div','cm-reading');
  reading.setAttribute('role','status');
  const chart = svg('svg',{viewBox:'-12 -12 1304 648','aria-hidden':'true',focusable:'false'});
  chart.append(svg('path',{class:'cm-ocean',d:sphere}), svg('path',{class:'cm-grid',d:grid}));
  const ranked = el('ol','cm-ranked');
  ranked.setAttribute('aria-label','Country and territory totals. Select to highlight on the map.');
  const keys = new Map(rows.map(r => [r.code,r]));
  const markers = svg('g',{}), ring = svg('circle',{class:'cm-ring',r:14});
  for (const [code,[x,y,d]] of Object.entries(outlines)) {
    const row = keys.get(code);
    const shape = svg('path',{class:'cm-land',d,'fill-rule':'evenodd'});
    if (d) chart.append(shape);
    if (!row) continue;
    const target = d.length < 90 ? svg('circle',{cx:x,cy:y,r:6}) : shape;
    if (target !== shape) markers.append(target);
    for (const part of new Set([shape,target])) {
      part.setAttribute('data-code',code);
      part.setAttribute('data-level',row.level);
      part.addEventListener('click',()=>select(row,true));
      const title = svg('title',{});
      title.textContent = row.name + ' · ' + number(row.views) + ' · ' + share(row.views,measured);
      part.append(title);
    }
  }
  chart.append(markers,ring);
  let selected;
  function select(row, reveal = false) {
    if (selected === row) return;
    selected?.button.setAttribute('aria-pressed','false');
    selected = row;
    row.button.setAttribute('aria-pressed','true');
    if (reveal) ranked.scrollTop = row.button.offsetTop - (ranked.clientHeight - row.button.offsetHeight)/2;
    const anchor = outlines[row.code];
    if (anchor) {
      ring.setAttribute('cx',anchor[0]);
      ring.setAttribute('cy',anchor[1]);
      ring.removeAttribute('visibility');
    } else ring.setAttribute('visibility','hidden');
    reading.replaceChildren(el('strong','',row.name + (anchor ? '' : ' (list only)')),
      el('span','',number(row.views)+' '+unit+' · '+share(row.views,measured)));
  }
  for (const row of rows) {
    const item = el('li');
    const button = el('button');
    row.button = button;
    button.type = 'button';
    button.setAttribute('aria-pressed','false');
    const key = el('i');
    key.dataset.level = row.level;
    key.setAttribute('aria-hidden','true');
    button.append(key,el('span','',row.name),el('b','',number(row.views)),el('span','cm-share',share(row.views,measured)));
    button.addEventListener('click',()=>select(row));
    item.append(button);
    ranked.append(item);
  }
  const legend = el('div','cm-legend');
  for (const [level,label] of ['Unlabelled',...bands.map(([,label]) => label)].entries()) {
    const key = el('i');
    key.dataset.level = level;
    const entry = el('span');
    entry.append(key,document.createTextNode(label));
    legend.append(entry);
  }
  figure.append(reading,chart,legend);
  frame.append(figure,ranked);
  select(rows[0]);
  return frame;
}

export function renderCountryMap(container, metrics, mode = modeOf(metrics)) {
  const report = countrySummary(metrics, mode);
  const panel = el('div','country-map');
  const title = el('div','cm-heading');
  title.append(el('h4','','Traffic by country and territory'),el('span','',filterLabel(mode) || ''));
  panel.append(title);
  const start = typeof metrics?.mapBegan === 'string' ? Date.parse(metrics.mapBegan) : NaN;
  const began = Number.isFinite(start) && start > Date.parse(metrics.from)
    ? ' Coverage starts ' + new Date(start).toISOString().slice(0,16).replace('T',' ') + ' UTC.' : '';
  if (!report?.measured) {
    panel.append(el('p','', 'No country breakdown available for this period and filter.' + began));
    container.append(panel);
    return;
  }
  const {rows,measured,other,unknown} = report;
  const unit = mode === 'opens' ? 'opens' : 'views';
  panel.append(el('p','',number(measured)+' of '+number(metrics.totalViews)+' site and tool '+unit+
    ' covered. Shares use the covered total.'+began));
  if (rows.length) {
    panel.append(atlas(report,unit));
  } else panel.append(el('p','','No country reached the reporting threshold in this selection.'));
  const remainder = el('div','cm-remainder');
  for (const [label,total] of [['Smaller groups',other],['Country unavailable',unknown]]) {
    if (total) remainder.append(el('span','',label+' · '+number(total)+' ('+share(total,measured)+')'));
  }
  if (remainder.childElementCount) panel.append(remainder);
  panel.append(el('p','cm-note','Cloudflare estimates the network’s country. VPNs and proxies can change it. '+
    'Names require at least five '+unit+' in one UTC day. '+(rows.length ?
    'Select a shaded area or a list entry. Circles mark countries, never individual locations. Made with Natural Earth.' : '')));
  container.append(panel);
}
