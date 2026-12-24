// The three summaries have different denominators. Never join them to each
// other, the tool rankings, referral names or individual requests.
const excluded = new Set(['site', 'noticeguide', 'pwncheck-kanon']);
const networks = new Map([
  ['access', 'Broadband or mobile'],
  ['cloud', 'Cloud or hosting'],
  ['other', 'Unclassified network'],
  ['unknown', 'Network unavailable']
]);
const grouped = new Map([['other', 'Smaller country groups'], ['unknown', 'Country unavailable']]);
const count = n => Number.isSafeInteger(n) && n >= 0;
const number = n => n.toLocaleString('en-CA');
function share(n,d) {
  const part = n / d;
  if (part > 0 && part < 0.0005) return '<0.1%';
  if (part < 1 && part >= 0.9995) return '>99.9%';
  return part.toLocaleString('en-CA', {style:'percent',maximumFractionDigits:1});
}

function categories(row) {
  if (!row) return null;
  const {measured, checked, verified, declared, automated} = row;
  const hits = verified + declared + automated;
  if (![measured, checked, verified, declared, automated].every(count) || !measured ||
      checked > measured || verified > checked || hits > measured) return null;
  return {measured, checked, verified, declared, automated, hits, unmarked:measured - hits};
}

function daysInReport(m) {
  if (!Array.isArray(m.daily)) return null;
  const dates = new Map();
  for (const row of m.daily) {
    if (typeof row?.day !== 'string' || !/^\d{4}-\d\d-\d\d$/.test(row.day) ||
        dates.has(row.day) || !count(row.views)) return null;
    dates.set(row.day, {views:row.views, covered:0, codes:new Set()});
  }
  return dates;
}

export function automationSummary(m) {
  if (!Array.isArray(m.tools)) return null;
  const seen = new Set();
  let views = 0;
  for (const t of m.tools) {
    if (typeof t?.tool !== 'string' || !t.tool || seen.has(t.tool) || !count(t.views)) return null;
    seen.add(t.tool);
    if (!excluded.has(t.tool)) views += t.views;
  }
  if (!count(views)) return null;
  if (m.hours || m.days === 1) {
    const totals = categories(m.automation);
    if (!totals || totals.measured > views) return null;
    const {total, flagged} = m.automation;
    if (total !== null || flagged !== null) {
      if (!count(total) || !total || total > totals.measured || !count(flagged) ||
          flagged > total || flagged > totals.hits || Boolean(totals.hits) !== Boolean(flagged)) return null;
    }
    return {views, ...totals, total, flagged};
  }
  // Daily reports can pool view counts only. Leave missing days as gaps.
  const dates = daysInReport(m), start = Date.parse(m.from);
  if (!dates || !Array.isArray(m.automationDays) || !count(m.days) || m.days < 2 || m.days > 365 ||
      Date.parse(m.through) - start !== (m.days - 1) * 86400000) return null;
  const trend = Array.from({length:m.days}, (_,i) => ({
    day:new Date(start + i*86400000).toISOString().slice(0,10)
  }));
  const totals = {measured:0, checked:0, verified:0, declared:0, automated:0};
  for (const row of m.automationDays) {
    const sum = categories(row), day = trend[(Date.parse(row?.day) - start) / 86400000];
    if (!sum || !day || day.day !== row.day || day.measured || !dates.has(row.day) ||
        sum.measured > dates.get(row.day).views) return null;
    Object.assign(day, sum);
    for (const key in totals) totals[key] += sum[key];
  }
  if (!totals.measured || totals.measured > views) return null;
  return {views, ...categories(totals), trend};
}

// Enforce the country threshold on each UTC date before summing any dates.
// An older or malformed response must never turn into a named small group.
export function dailySummary(m, field, selected = '') {
  if (m.hours || !['networks','countries'].includes(field) ||
      !Array.isArray(m.daily) || !Array.isArray(m[field])) return null;
  const dates = daysInReport(m), totals = new Map();
  if (!dates) return null;
  let views = 0, measured = 0;
  for (const [day, row] of dates) {
    if (!selected || selected === day) views += row.views;
  }
  if (!count(views) || selected && !dates.has(selected)) return null;
  for (const row of m[field]) {
    const date = dates.get(row?.day);
    if (!date || !count(row.views) || !row.views || typeof row.code !== 'string' ||
        date.codes.has(row.code)) return null;
    if (field === 'networks') {
      if (!networks.has(row.code)) return null;
    } else if (!grouped.has(row.code) &&
        (row.views < 5 || !/^[A-Z]{2}$/.test(row.code) || ['XX','ZZ'].includes(row.code))) return null;
    date.codes.add(row.code);
    date.covered += row.views;
    if (date.covered > date.views) return null;
    if (selected && selected !== row.day) continue;
    totals.set(row.code, (totals.get(row.code) || 0) + row.views);
    measured += row.views;
  }
  const rows = [...totals].sort(([a,x],[b,y]) =>
    Number(grouped.has(a)) - Number(grouped.has(b)) || y - x || a.localeCompare(b));
  return {views, measured, rows, dates:[...dates.keys()].sort().reverse()};
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function bar(value, base) {
  const track = el('span', undefined, 'signal-bar');
  track.setAttribute('aria-hidden','true');
  const fill = el('span');
  fill.style.width = 100 * value / base + '%';
  track.append(fill);
  return track;
}

function bars(rows, base) {
  const list = el('ul', undefined, 'signal-rows');
  for (const [label, value] of rows) {
    const item = el('li');
    item.append(el('span', label), el('strong', number(value) + ' · ' + share(value,base)), bar(value,base));
    list.append(item);
  }
  return list;
}

function measure(label, value, base) {
  const block = el('div', undefined, 'signal-measure');
  block.append(el('span', label), el('strong', number(value) + ' of ' + number(base) + ' · ' + share(value,base)),
    bar(value,base));
  return block;
}

function dayChart(rows) {
  const figure = el('figure', undefined, 'signal-trend');
  const plot = el('div');
  plot.setAttribute('aria-hidden','true');
  const columns = rows.map(row => {
    const col = el('span');
    if (!row.measured) col.className = 'signal-gap';
    else {
      const fill = el('span');
      fill.style.height = 100 * row.hits / row.measured + '%';
      col.append(fill);
    }
    plot.append(col);
    return col;
  });
  const slider = el('input');
  Object.assign(slider, {type:'range', min:0, max:rows.length-1, step:1, value:rows.length-1});
  slider.setAttribute('aria-label','Daily share of tool views with automation signals');
  const reading = el('div');
  let active;
  function inspect() {
    const i = slider.valueAsNumber, {day, measured, hits} = rows[i];
    active?.classList.remove('signal-active');
    active = columns[i];
    active.classList.add('signal-active');
    const date = day + (i === rows.length - 1 ? ' so far' : '');
    const text = measured ? number(hits) + ' of ' + number(measured) + ' · ' + share(hits,measured) : 'No readings';
    reading.replaceChildren(el('span',date), el('strong',text));
    slider.setAttribute('aria-valuetext', date + ', ' + text);
  }
  slider.addEventListener('input',inspect);
  inspect();
  figure.append(el('figcaption','Daily share · 0–100% · UTC'), plot, slider, reading);
  if (rows.some(row=>!row.measured)) figure.append(el('small','Stripes mark days without readings.'));
  return figure;
}

function showAutomation(root,m) {
  root.append(el('h4','How much tool traffic showed signs of automation?'));
  if (!m.hours && m.days !== 1) {
    root.append(el('p','Choose Today or a period in hours to see estimated unique IPs with a signal.'));
  }
  const report = automationSummary(m);
  if (!report) {
    root.append(el('p','No usable automation readings for this period. Earlier views cannot be classified after the fact.'));
    return;
  }
  const {views, measured, checked, hits, total, flagged, verified, declared, automated, unmarked, trend} = report;
  const grid = el('div', undefined, 'signal-grid');
  const estimates = el('div', undefined, 'signal-highlights');
  if (!trend) estimates.append(total === null ? el('p','Too many addresses for a reliable estimate. Try a shorter period.') :
    measure('Estimated unique IPs with a signal', flagged, total));
  estimates.append(measure('Tool views with a signal', hits, measured));
  if (trend) estimates.append(dayChart(trend));
  const breakdown = el('div');
  breakdown.append(el('h5','What the counter detected per view'),
    bars([...(checked ? [['Cloudflare verified bot', verified]] : []), ['Identified as a crawler', declared],
      ['Headless browser or script', automated], ['No recognised signal', unmarked]], measured));
  if (checked < measured) breakdown.append(el('p',checked ?
    'Cloudflare supplied verification on ' + number(checked) + ' of ' + number(measured) + ' views.' :
    'Cloudflare verification unavailable.'));
  grid.append(estimates, breakdown);
  const details = el('details');
  details.append(el('summary','What can these signals miss?'),
    el('p','Each view counts once. Cloudflare verification takes priority when supplied. Other signals come from how the software identifies itself. It can hide or imitate a browser.'),
    el('p','The counter misses crawlers that skip the page script. Automated tests and link previews can count. Shared IPs can carry both kinds of activity. One signal on any tool puts that IP in the estimate once for this period.'));
  root.append(el('p',number(measured) + ' of ' + number(views) + ' eligible tool views checked. A view without a signal could still come from a bot.'),
    grid, details);
}

function showDaily(field, report) {
  const country = field === 'countries';
  const block = el('div', undefined, country ? 'signal-country' : 'signal-network');
  block.append(el('h5',country ? 'Country of connection' : 'Network group'));
  if (!report || !report.measured) {
    block.append(el('p',report ? 'No readings for this selection.' : 'This breakdown is unavailable.'));
    return block;
  }
  const {measured, views, rows} = report;
  block.append(el('p',number(measured) + ' of ' + number(views) + ' pageviews covered'));
  const names = country && typeof Intl.DisplayNames === 'function' ?
    new Intl.DisplayNames('en-CA',{type:'region'}) : null;
  const labels = rows.map(([code,n]) => [country ? grouped.get(code) || names?.of(code) || code : networks.get(code), n]);
  block.append(bars(labels.slice(0,6), measured));
  if (labels.length > 6) {
    const more = el('details');
    more.append(el('summary','Show remaining groups (' + (labels.length-6) + ')'), bars(labels.slice(6), measured));
    block.append(more);
  }
  block.append(el('p',country ?
    'Countries appear after five views in one UTC day. Smaller groups stay pooled. VPNs can change the reported country.' :
    'Selected network numbers (ASNs) identify broad groups. A broadband provider can serve businesses. A cloud network can carry VPN traffic. Neither proves residential use or automation.'));
  return block;
}

export function renderSignals(root, m) {
  const box = el('section', undefined, 'traffic-signals');
  root.append(box);
  showAutomation(box,m);
  if (m.hours) {
    box.append(el('p','Choose Today or a report in days for the older daily country and network groups.'));
    return;
  }
  box.append(el('h4','Countries and networks across all pages'),
    el('p','These charts cover all pageviews. The tool audience panel separately compares Canadian and broadband or mobile traffic without recognised automation.'));
  const countries = dailySummary(m,'countries'), groups = dailySummary(m,'networks');
  const dates = (countries || groups)?.dates;
  const grid = el('div', undefined, 'signal-grid');
  grid.setAttribute('aria-live','polite');
  if (dates?.length > 1) {
    const select = el('select');
    select.add(new Option('All selected days',''));
    for (const day of dates) select.add(new Option(day,day));
    const label = el('label','Country and network totals · UTC ');
    label.append(select);
    box.append(label);
    select.addEventListener('change', () => draw(select.value));
  }
  function draw(day) {
    grid.replaceChildren(showDaily('countries',day ? dailySummary(m,'countries',day) : countries),
      showDaily('networks',day ? dailySummary(m,'networks',day) : groups));
  }
  draw('');
  box.append(grid);
}
