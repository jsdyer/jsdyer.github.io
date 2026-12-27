// Search Console days are Pacific calendar dates. UTC is only used to step
// between date labels, including across daylight saving time changes.
const dayMs = 86400000;
const release = Date.parse('2026-12-26');
const iso = time => new Date(time).toISOString().slice(0, 10);
const slug = key => typeof key === 'string' && (key === '/' || /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(key));
const count = n => Number.isSafeInteger(n) && n >= 0;
const groups = ['tools', 'queries', 'pairs'];

function check(ok) {
  // Keep terms and private URLs out of errors.
  if (!ok) throw Error('The private Search Console report did not validate. Check the latest collection run.');
}

function checkRow(row, keys) {
  check(Array.isArray(row) && row.length === keys + 3);
  const [clicks, impressions, position] = row.slice(keys);
  check(count(clicks) && count(impressions) && (!clicks || impressions > 0));
  check(position === null || (Number.isFinite(position) && position >= 1));
}

export function readHistory(data) {
  check(data?.version === 1 && Array.isArray(data.days));
  const stamp = data.generated;
  check(typeof stamp === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$/.test(stamp) &&
    Number.isFinite(Date.parse(stamp)) && iso(Date.parse(stamp)) === stamp.slice(0, 10));
  let previous = '';
  for (const day of data.days) {
    const date = day?.date;
    check(typeof date === 'string' && /^\d{4}-\d\d-\d\d$/.test(date) && Number.isFinite(Date.parse(date)) &&
      date === iso(Date.parse(date)) && date > previous && date <= stamp.slice(0, 10));
    previous = date;
    checkRow(day.site, 0);
    check(Array.isArray(day.limited) && day.limited.every(k => groups.includes(k)));
    for (const group of groups) {
      const keys = group === 'pairs' ? 2 : 1;
      const unique = new Set();
      check(Array.isArray(day[group]));
      for (const row of day[group]) {
        checkRow(row, keys);
        if (group !== 'queries') check(slug(row[0]));
        if (group !== 'tools') check(typeof row[keys - 1] === 'string' && row[keys - 1].trim());
        const key = keys === 1 ? row[0] : JSON.stringify([row[0], row[1]]);
        check(!unique.has(key));
        unique.add(key);
      }
    }
  }
  return data;
}

// Use Google's separate totals for the property, pages, terms and page terms.
// An absent row could reflect privacy filtering or truncation. Distinguish it
// from a reported zero and never infer site totals by summing grouped data.
function accumulate(item, row) {
  item ??= {clicks:0, impressions:0, reportedDays:0, weighted:0};
  const [clicks, impressions, position] = row.slice(-3);
  item.clicks += clicks;
  item.impressions += impressions;
  item.reportedDays++;
  if (impressions && position === null) item.weighted = null;
  else if (item.weighted !== null) item.weighted += impressions * position;
  check(count(item.clicks) && count(item.impressions) && (item.weighted === null || Number.isFinite(item.weighted)));
  return item;
}

function metrics(item) {
  if (!item) return {clicks:null, impressions:null, ctr:null, position:null, reportedDays:0};
  const {clicks, impressions, reportedDays, weighted} = item;
  return {clicks, impressions, reportedDays, ctr:impressions ? clicks / impressions : null,
    position:impressions && weighted !== null ? weighted / impressions : null};
}

function period(days, tool) {
  const tools = new Map(), queries = new Map();
  let site;
  for (const day of days) {
    site = accumulate(site, day.site);
    for (const row of day.tools) tools.set(row[0], accumulate(tools.get(row[0]), row));
    for (const row of tool ? day.pairs : day.queries) {
      if (tool && row[0] !== tool) continue;
      const term = tool ? row[1] : row[0];
      queries.set(term, accumulate(queries.get(term), row));
    }
  }
  const total = tool ? tools.get(tool) : site;
  return {tools, queries, total:{start:days[0].date, end:days.at(-1).date, ...metrics(total)}};
}

function reconcile(first, second) {
  const keys = new Set([...first.keys(), ...second.keys()]);
  return Array.from(keys, key => ({
    key, before:metrics(first.get(key)), after:metrics(second.get(key)),
    seenBefore:first.has(key), seenAfter:second.has(key),
  }));
}

function waiting(reason) {
  return {waiting:true, reason, length:0, before:null, after:null, tools:[], queries:[], limited:[]};
}

export function compareHistory(report, days, mode = 'rolling', tool = '') {
  check(Number.isSafeInteger(days) && days > 0 && ['rolling', 'release'].includes(mode));
  const calendar = report.days;
  if (!calendar.length) return waiting('short');
  const latest = Date.parse(calendar.at(-1).date);
  let length = days, start = latest - (2 * days - 1) * dayMs, after = latest - (days - 1) * dayMs;
  if (mode === 'release') {
    if (latest <= release) return waiting('pending');
    // Exclude the mixed launch day and anchor both windows to the release.
    length = Math.min(days, (latest - release) / dayMs);
    start = release - length * dayMs;
    after = release + dayMs;
  }
  if (start < Date.parse(calendar[0].date)) return waiting('short');
  function span(from) {
    const first = iso(from), last = iso(from + (length - 1) * dayMs);
    return calendar.filter(d => d.date >= first && d.date <= last);
  }
  const left = span(start), right = span(after);
  if (left.length !== length || right.length !== length) return waiting('gap');
  const first = period(left, tool), second = period(right, tool);
  const limited = new Set([...left, ...right].flatMap(d => d.limited));
  return {
    waiting:false, length, before:first.total, after:second.total, limited:[...limited],
    tools:reconcile(first.tools, second.tools), queries:reconcile(first.queries, second.queries),
  };
}

export function trendHistory(report, tool = '') {
  const series = [];
  for (const day of report.days) {
    const time = Date.parse(day.date);
    if (series.length) {
      for (let t = Date.parse(series.at(-1).date) + dayMs; t < time; t += dayMs)
        series.push({date:iso(t), missing:true, reported:false, ...metrics()});
    }
    const row = tool ? day.tools.find(r => r[0] === tool) : day.site;
    const item = row && accumulate(null, row);
    series.push({date:day.date, missing:false, reported:Boolean(row), ...metrics(item)});
  }
  return series;
}
