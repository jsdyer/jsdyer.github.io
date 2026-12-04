const feed = 'https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/service-checks.json';
const runs = 'https://github.com/jsdyer/jsdyer.github.io/actions/runs/';
const validTime = date => typeof date === 'string' && Number.isFinite(Date.parse(date));
const time = date => date ? new Date(date).toISOString().slice(0,16).replace('T',' ') + ' UTC' : 'None recorded';
const validResult = item => item && typeof item.name === 'string' && item.name &&
  typeof item.ok === 'boolean' && typeof item.detail === 'string' &&
  (item.status === null || Number.isInteger(item.status));
const runId = value => /^\d+$/.test(value);

export function validateScheduled(data) {
  if (data?.schema !== 1 || !validTime(data.checked_at) || !runId(data.run_id) ||
      !Array.isArray(data.checks) || !data.checks.length || !Array.isArray(data.events) ||
      data.checks.some(row => !validResult(row) || !Number.isFinite(row.ms) || !validTime(row.since) ||
        !Number.isSafeInteger(row.consecutive) || row.consecutive < 1 ||
        ![row.last_ok,row.last_failure].every(at => at === null || validTime(at))) ||
      data.events.some(event => !validResult(event) || !validTime(event.at) || !runId(event.run_id))) {
    throw Error('Unexpected scheduled check data');
  }
  return data;
}

function node(tag, text) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  return item;
}

function link(text, url) {
  const item = node('a',text);
  item.href = url;
  item.referrerPolicy = 'no-referrer';
  return item;
}

function source(row) {
  try {
    const url = new URL(row.url);
    if (url.protocol === 'https:' && !url.username && !url.password) return link(row.name,url.href);
  } catch { /* The check result still matters if the source link is absent. */ }
  return document.createTextNode(row.name);
}

const detail = row => (row.status !== null ? 'HTTP ' + row.status : 'No HTTP response') + ' · ' + row.detail;

function current(row) {
  const item = node('li');
  const title = node('strong', row.ok ? 'Passed · ' : 'Failed · ');
  title.append(source(row));
  const count = row.consecutive + (row.consecutive === 1 ? ' check' : ' consecutive checks');
  item.append(title, node('br'), detail(row) + ' · ' + Math.round(row.ms) + ' ms',
    node('br'), count + ' since ' + time(row.since),
    node('br'), row.ok ? 'Latest failure · ' + time(row.last_failure) : 'Latest success · ' + time(row.last_ok));
  return item;
}

function list(items) {
  const box = node('ul');
  box.append(...items);
  return box;
}

function fold(title, items) {
  const details = node('details');
  details.append(node('summary',title), list(items));
  return details;
}

function render(target, report) {
  const failed = report.checks.filter(row => !row.ok), passed = report.checks.filter(row => row.ok);
  const heading = node('p');
  const age = Date.now() - Date.parse(report.checked_at);
  if (age > 2 * 3600000) heading.append(node('strong','Overdue · The latest results are more than two hours old.'), node('br'));
  heading.append(link('Last completed sample · ' + time(report.checked_at),runs + report.run_id),
    ' · ' + failed.length + ' of ' + report.checks.length + ' checks failed.');
  target.replaceChildren(heading);
  if (failed.length) target.append(list(failed.map(current)));
  if (passed.length) target.append(fold('Passing samples (' + passed.length + ')',passed.map(current)));
  const history = report.events.map(event => {
    const item = node('li');
    item.append(link(time(event.at),runs + event.run_id), ' · ',
      node('strong',event.ok ? 'Recovered' : 'Failed'), ' · ' + event.name + ' · ' + detail(event));
    return item;
  });
  target.append(history.length ? fold('Recent failures and recoveries (' + history.length + ')',history) :
    node('p','No changes to report in the saved history.'));
}

export async function loadScheduledChecks(target, signal) {
  target.textContent = 'Loading scheduled samples…';
  try {
    const response = await fetch(feed,{
      credentials:'omit', referrerPolicy:'no-referrer', redirect:'error', cache:'no-store',
      signal:AbortSignal.any([signal,AbortSignal.timeout(15000)]),
    });
    if (!response.ok) throw Error();
    const report = validateScheduled(await response.json());
    if (!signal.aborted) render(target,report);
  } catch {
    if (!signal.aborted) target.textContent = 'Scheduled sample results unavailable. Check the workflow history below.';
  }
}
