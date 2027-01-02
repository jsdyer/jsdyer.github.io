import {initializePageChecks} from './page-checks.mjs';
import {sampleDetail} from './report-time.mjs';
import { SERVICE } from '../assets/service.mjs?v=api-1';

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

const detail = sampleDetail;

export function sampleRoute(row) {
  if (!row.tool && !row.experience) return 'Site check';
  try {
    const url = new URL(row.url);
    if (url.origin === 'https://coolcode.ca' && !url.username && !url.password) return 'CoolCode page';
    if (url.protocol === 'https:') return url.origin === new URL(SERVICE).origin ?
      'Via shared Worker' : 'Outside shared Worker';
  } catch { /* Older reports may omit the source URL. */ }
  return 'Tool check';
}

// Group only failures with no HTTP response. Older samples may omit a URL.
export function sharedConnections(rows) {
  const hosts = new Map();
  for (const row of rows) {
    if (row.ok || row.status !== null) continue;
    try {
      const url = new URL(row.url);
      if (url.protocol !== 'https:' || url.username || url.password) continue;
      hosts.set(url.host,(hosts.get(url.host) || 0) + 1);
    } catch { /* Keep the individual result. */ }
  }
  return [...hosts].filter(([,n])=>n>1).map(([host,n])=>
    n+' checks got no HTTP response from '+host+' on the same run.').join(' ');
}

function current(row) {
  const item = node('li');
  const title = node('strong', row.ok ? 'Passed · ' : 'Failed · ');
  title.append(source(row));
  const count = row.consecutive + (row.consecutive === 1 ? ' check' : ' consecutive checks');
  item.append(title, ' · ' + sampleRoute(row), node('br'), detail(row) + ' · ' + Math.round(row.ms) + ' ms',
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

function render(target, report, compact) {
  const failed = report.checks.filter(row => !row.ok), passed = report.checks.filter(row => row.ok);
  const heading = node('p');
  const age = Date.now() - Date.parse(report.checked_at);
  if (age > 2 * 3600000) heading.append(node('strong','Overdue · The latest results are more than two hours old.'), node('br'));
  heading.append(link('Last completed sample · ' + time(report.checked_at),runs + report.run_id),
    ' · ' + failed.length + ' of ' + report.checks.length + ' checks failed.');
  const shared = sharedConnections(failed);
  if (shared) heading.append(node('br'),shared);
  target.replaceChildren(heading);
  if (failed.length) target.append(list(failed.map(current)));
  if (!compact && passed.length) target.append(fold('Passing samples (' + passed.length + ')',passed.map(current)));
  const history = (compact ? report.events.slice(0,3) : report.events).map(event => {
    const item = node('li');
    const check = event.id && report.checks.find(row => row.id === event.id);
    item.append(link(time(event.at),runs + event.run_id), ' · ',
      node('strong',event.ok ? 'Recovered' : 'Failed'), ' · ' + event.name + (check ? ' · ' + sampleRoute(check) : '') + ' · ' + detail(event));
    return item;
  });
  if (!history.length) target.append(node('p','No changes to report in the saved history.'));
  else if (compact) {
    const last = report.events[0];
    const recent = fold('Latest failures and recoveries ('+history.length+')',history);
    recent.querySelector('summary').append(' · '+last.name+(last.ok?' recovered':' failed')+' · '+time(last.at));
    target.append(recent);
  }
  else target.append(fold('Recent failures and recoveries (' + history.length + ')',history));
}

// Both panels show the same public observation. Share requests within this
// sign-in, including overlapping opens, and let either refresh update both.
export function initializeScheduledChecks(signal, full, compact, notify=()=>{}, tools=[]) {
  const updatePages = initializePageChecks(signal, tools);
  let pending, loaded = 0;
  async function fetchReport() {
    full.textContent = compact.textContent = 'Loading scheduled samples…';
    try {
      const response = await fetch(feed,{
        credentials:'omit', referrerPolicy:'no-referrer', redirect:'error', cache:'no-store',
        signal:AbortSignal.any([signal,AbortSignal.timeout(15000)]),
      });
      if (!response.ok) throw Error();
      const report = validateScheduled(await response.json());
      if (signal.aborted) return;
      render(full,report,false);
      render(compact,report,true);
      updatePages(report);
      notify(report);
      loaded = Date.now();
    } catch {
      if (!signal.aborted) {updatePages(null);notify(null);}
      loaded = 0;
      if (!signal.aborted) full.textContent = compact.textContent =
        'Scheduled sample results unavailable. See workflow history in Service status.';
    }
  }
  return function load(refresh = false) {
    if (signal.aborted) return;
    if (pending) return pending;
    if (!refresh && Date.now() - loaded < 60000) return;
    pending = fetchReport().finally(() => { pending = null; });
    return pending;
  };
}
