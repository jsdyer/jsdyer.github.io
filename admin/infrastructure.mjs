// Presentation only. Points are chronological, and null means unmeasured.
const number = new Intl.NumberFormat('en-CA');
const compact = new Intl.NumberFormat('en-CA',{notation:'compact',maximumFractionDigits:1});
const known = n => Number.isSafeInteger(n) && n >= 0;
const value = n => known(n) ? number.format(n) : 'Unrecorded';
const el = (tag, text, cls) => {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (cls) item.className = cls;
  return item;
};
function button(text, label) {
  const b = el('button',text);
  b.type = 'button';
  if (label) b.setAttribute('aria-label',label);
  return b;
}

export function renderSeries({title, points, metrics, note, inspect, initial = 0}) {
  const chart = el('div',undefined,'infra-chart');
  const head = el('div',undefined,'infra-head');
  const select = el('select');
  select.setAttribute('aria-label',title + ' metric');
  for (const label of metrics) select.add(new Option(label));
  select.selectedIndex = initial;
  head.append(el('h4',title),select);
  const frame = el('div',undefined,'infra-frame');
  const top = el('small','', 'infra-max');
  const grid = el('div',undefined,'infra-bars');
  grid.setAttribute('role','group');
  const ends = el('div',undefined,'infra-ends');
  ends.append(el('span',points[0].tick),el('span',points.at(-1).tick));
  frame.append(top,el('small','0','infra-zero'),grid,ends);
  const navigation = el('div',undefined,'infra-tools');
  const previous = button('←',title + ' previous point');
  const next = button('→',title + ' next point');
  const peak = button('');
  const jump = button('Inspect attempt');
  navigation.append(previous,next,peak);
  if (inspect) navigation.append(jump);
  const readout = el('div',undefined,'infra-readout');
  readout.setAttribute('role','status');
  readout.setAttribute('aria-atomic','true');
  let selected = points.length - 1, best;
  function choose(index, focus = false) {
    selected = index;
    const point = points[index], key = select.selectedIndex;
    Array.from(grid.children).forEach((b,i) => {
      b.setAttribute('aria-pressed',String(i === index));
      b.tabIndex = i === index ? 0 : -1;
    });
    if (focus) grid.children[index].focus();
    previous.disabled = index === 0;
    next.disabled = index === points.length-1;
    const list = el('div',undefined,'infra-figures');
    for (const [i,label] of metrics.entries()) {
      if (i === key) continue;
      list.append(el('span',label + ' ' + value(point.values[i])));
    }
    readout.replaceChildren(el('strong',metrics[key] + ' · ' + value(point.values[key])),
      el('div',point.label),list);
  }
  function plot() {
    const key = select.selectedIndex, metric = metrics[key];
    grid.replaceChildren();
    grid.setAttribute('aria-label',title+' · '+metric+'. Use left and right arrow keys to explore.');
    let high = 0;
    best = -1;
    for (const [i,p] of points.entries()) {
      const n = p.values[key];
      if (!known(n)) continue;
      high = Math.max(high,n);
      if (!p.partial && n > 0 && (best < 0 || n >= points[best].values[key])) best = i;
    }
    top.textContent = high ? compact.format(high) : '';
    peak.hidden = best < 0;
    if (best >= 0) {
      peak.textContent = (inspect ? 'Peak' : 'Full-hour peak') + ' · ' + number.format(points[best].values[key]);
      peak.title = points[best].label;
    }
    points.forEach((point,i) => {
      const n = point.values[key];
      const label = point.label+' · '+metric+' · '+value(n);
      const b = button('',label);
      b.title = label;
      const fill = el('span',undefined,'infra-fill');
      fill.setAttribute('aria-hidden','true');
      if (known(n) && n > 0) fill.style.height = Math.max(1,100*n/high)+'%';
      else b.dataset.empty = known(n) ? 'zero' : 'missing';
      if (point.partial) b.className = 'infra-partial';
      b.append(fill);
      if (point.outcome) {
        b.dataset.outcome = point.outcome;
        const mark = el('span',point.outcome,'infra-marker');
        mark.setAttribute('aria-hidden','true');
        b.append(mark);
      }
      b.addEventListener('click',()=>choose(i));
      b.addEventListener('keydown',event=>{
        const target = {ArrowLeft:i-1,ArrowRight:i+1,Home:0,End:points.length-1}[event.key];
        if (!Number.isInteger(target)) return;
        event.preventDefault();
        choose(Math.max(0,Math.min(points.length-1,target)),true);
      });
      grid.append(b);
    });
    choose(selected);
  }
  previous.addEventListener('click',()=>choose(selected-1));
  next.addEventListener('click',()=>choose(selected+1));
  peak.addEventListener('click',()=>choose(best));
  jump.addEventListener('click',()=>inspect(selected));
  select.addEventListener('change',plot);
  if (inspect) chart.classList.add('infra-journal');
  chart.append(head,frame,navigation,readout,el('small',note));
  plot();
  return chart;
}

const fields = {
  worker: [['requests','Worker requests'],['subrequests','Outbound subrequests']],
  database: [['readQueries','Read queries'],['writeQueries','Write queries'],['rowsRead','Rows read'],['rowsWritten','Rows written']],
};
function valuesFor(row, group, statuses) {
  const values = fields[group].map(([key])=>row[key]);
  if (!values.every(known)) return null;
  if (group === 'worker') {
    if (!Array.isArray(row.outcomes)) return null;
    const outcomes = new Map();
    for (const item of row.outcomes) {
      if (!statuses.includes(item?.status) || outcomes.has(item.status) || !known(item.requests)) return null;
      outcomes.set(item.status,item.requests);
    }
    if ([...outcomes.values()].reduce((sum,n)=>sum+n,0) !== row.requests) return null;
    values.push(...statuses.map(status=>outcomes.get(status) ?? 0));
  }
  return values;
}

// Reject missing or non-contiguous series. An older companion may only have
// totals. In that case there is nothing to infer about individual clock hours.
export function hourlyModel(report, group) {
  const rows = report.hourly?.[group], total = report[group];
  const start = Date.parse(report.start), end = Date.parse(report.end);
  if (!total || !Array.isArray(rows) || end-start !== 86400000 || rows.length < 24 || rows.length > 25) return null;
  if (group === 'worker' && !Array.isArray(total.outcomes)) return null;
  const statuses = group === 'worker' ? total.outcomes.map(o=>o?.status) : [];
  if (!statuses.every(s=>typeof s === 'string' && s)) return null;
  const totals = valuesFor(total,group,statuses);
  if (!totals) return null;
  const metrics = [...fields[group].map(([,label])=>label),...statuses];
  const sums = totals.map(()=>0), points = [];
  let cursor = start;
  const utc = ms => new Date(ms).toISOString().slice(0,19).replace('T',' ');
  for (const row of rows) {
    const from = Date.parse(row?.start), to = Date.parse(row?.end);
    const boundary = Math.floor(cursor/3600000)*3600000 + 3600000;
    if (from !== cursor || to <= from || to !== Math.min(boundary,end)) return null;
    const values = valuesFor(row,group,statuses);
    if (!values) return null;
    values.forEach((n,i)=>sums[i] += n);
    const partial = to-from < 3600000;
    const label = utc(from)+' – '+utc(to).slice(11)+' UTC'+(partial?' · partial hour':'');
    points.push({tick:utc(from).slice(5,16), label, values, partial});
    cursor = to;
  }
  if (cursor !== end || totals.some((n,i)=>n!==sums[i])) return null;
  return {title:group === 'worker' ? 'Visitor API by hour' : 'D1 by hour',
    metrics, points, note:'Select a bar for exact counts. Times are UTC.' +
      (points.some(p=>p.partial) ? ' Stripes mark partial hours, excluded from the peak.' : '')};
}

export function usageGraphs(report) {
  const box = el('div',undefined,'infra-grid');
  const missing = [];
  for (const group of ['worker','database']) {
    if (!report[group]) continue;
    const model = hourlyModel(report,group);
    if (model) box.append(renderSeries(model));
    else missing.push(group === 'worker' ? 'Worker' : 'D1');
  }
  if (missing.length) box.append(el('small',missing.join(' and ')+' hourly detail unavailable. See the 24-hour totals below.'));
  return box;
}
