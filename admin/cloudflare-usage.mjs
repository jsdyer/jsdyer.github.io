import {workerPressure,routePanel,target} from './worker-pressure.mjs';
import {usageGraphs} from './infrastructure.mjs';
import {ownerFetch} from './session.mjs';
const endpoint = 'https://coolcode-admin-metrics.jeffdyer.workers.dev/admin/cloudflare';
const numbers = new Intl.NumberFormat('en-CA');
const utc = date => new Date(date).toISOString().slice(0, 16).replace('T', ' ');
const freeLimits = [['invocations', 'Worker requests · estimate', 100000],
  ['rowsWritten', 'D1 rows written', 100000], ['rowsRead', 'D1 rows read', 5000000]];

function counts(report, fields) {
  return report && fields.every(field => Number.isSafeInteger(report[field]) && report[field] >= 0);
}

function element(tag, text) {
  const result = document.createElement(tag);
  result.textContent = text;
  return result;
}

function metrics(caption, rows) {
  const table = document.createElement('table');
  table.append(element('caption', caption));
  const body = table.createTBody();
  for (const [label, value] of rows) {
    const row = body.insertRow();
    const key = element('th', label);
    key.scope = 'row';
    row.append(key);
    row.insertCell().textContent = numbers.format(value);
  }
  return table;
}

function datasetIssue(label, code) {
  const reasons = {
    analytics_binding_missing: 'Check the ANALYTICS_SQL binding on the companion Worker.',
    database_id_missing: 'Set REPORTS_DATABASE_ID on the metrics Worker to the UUID of the D1 database you want to monitor.',
    query_failed: 'Cloudflare declined the analytics query. Check the companion version and the dataset in Cloudflare.',
    query_retryable: 'Try refreshing the panel again in a moment.',
    invalid_result: 'The analytics response did not contain the expected counts.'
  };
  const message = label + ' measurements unavailable for this interval.';
  return Object.hasOwn(reasons, code) ? message + ' ' + reasons[code] : message;
}

function dailyUsage({account, accountWorkers, end, issues}) {
  const box = element('section', '');
  box.className = 'infra-efficiency';
  box.append(element('h4', 'Free plan · All Workers and D1 databases in this account'));
  const start = new Date(end).toISOString().slice(0, 10) + 'T00:00:00.000Z';
  const valid = (row, fields) => counts(row, fields) && row.start === start && row.end === end;
  const hasD1 = valid(account, ['rowsWritten', 'rowsRead']);
  const hasWorkers = valid(accountWorkers, ['invocations']);
  const list = element('dl', '');
  for (const [field, label, limit] of freeLimits) {
    const isWorker = field === 'invocations';
    if (isWorker ? !hasWorkers : !hasD1) continue;
    const used = (isWorker ? accountWorkers : account)[field];
    const item = element('div', '');
    const value = element('dd', '≈' + numbers.format(used) + ' of ' + numbers.format(limit));
    const bar = element('meter', '');
    bar.max = limit;
    bar.value = Math.min(limit, used);
    bar.style.width = '100%';
    bar.optimum = 0;
    bar.low = 0.8 * limit;
    bar.high = 0.95 * limit;
    bar.setAttribute('aria-label', label + ' against daily limit');
    const percent = Math.floor(used * 1000 / limit) / 10;
    const share = (used && !percent ? 'Under 0.1' : numbers.format(percent)) + '%';
    const status = isWorker ? share + ' · Estimated invocations' :
      used >= limit ? 'Estimate at or above limit. Check Cloudflare usage.' : share + ' estimated · ' + numbers.format(limit - used) + ' left';
    value.append(element('small', status), bar);
    item.append(element('dt', label), value);
    list.append(item);
  }
  if (list.childElementCount) box.append(list);
  if (hasWorkers) {
    const left = target - accountWorkers.invocations;
    box.append(element('small', left > 0 ? numbers.format(left) + ' more invocations would reach our ' +
      numbers.format(target) + ' daily target.' : 'Our ' + numbers.format(target) + ' daily target has been reached. The free allowance is separate.'));
  }
  if (!hasWorkers) box.append(element('p', datasetIssue('Account-wide Workers', issues?.accountWorkers)));
  if (!hasD1) box.append(element('p', datasetIssue('Account-wide D1', issues?.account)));
  box.append(element('small', utc(start) + ' to ' + utc(end).slice(11) +
    ' UTC. Resets at 00:00 UTC. Analytics estimates may lag or use sampling. Check the Cloudflare dashboard before changing plans.'));
  return box;
}

export function usageFailure(status, body) {
  if (status === 503 && (body?.code === 'owner_verification_unavailable' || body?.error === 'Owner verification unavailable.')) {
    return 'The metrics Worker could not verify your sign-in with the visitor API (HTTP 503). Open Connect live usage for the verifyOwner fix.';
  }
  if (status === 503 && (body?.code === 'analytics_unavailable' || body?.error === 'Cloudflare analytics are unavailable.')) {
    return 'Sign-in succeeded. Cloudflare usage queries failed (HTTP 503). ' +
      [datasetIssue('Worker', body?.issues?.worker), datasetIssue('D1', body?.issues?.database),
        datasetIssue('Account-wide D1', body?.issues?.account),
        datasetIssue('Account-wide Workers', body?.issues?.accountWorkers)].join(' ');
  }
  if (status === 403) return 'The metrics Worker denied access. Check the owner account used for this admin session.';
  if (status === 429) return 'The metrics Worker reached a request limit. Try refreshing in a moment.';
  return 'Cloudflare usage is unavailable (HTTP ' + status + '). Check the provider dashboards or Connect live usage below.';
}

export function initializeCloudflareUsage(session, privateRequest) {
  const panel = document.getElementById('cloudflare-panel');
  const message = document.getElementById('cloudflare-message');
  const results = document.getElementById('cloudflare-results');
  const button = document.getElementById('refresh-cloudflare');
  let started = false;

  async function load() {
    if (button.disabled || session.signal.aborted) return;
    started = true;
    button.disabled = true;
    results.replaceChildren();
    message.textContent = 'Loading Cloudflare measurements…';
    try {
      const options = {
        cache: 'no-store', credentials: 'omit',
        redirect: 'error', referrerPolicy: 'no-referrer',
        signal: AbortSignal.any([session.signal, AbortSignal.timeout(15000)]),
      };
      // Verify that the designated service is available before sending the owner's token.
      const probe = await fetch(endpoint, options);
      if (probe.status !== 401 || (await probe.json()).error !== 'Owner sign-in required.') throw Error();
      if (session.signal.aborted) return;
      const response = await ownerFetch(session,'/admin/saved/metrics',endpoint, {...options, headers: {Authorization: 'Bearer ' + session.token}});
      if (response.status === 401) return session.lock();
      if (!response.ok) {
        const detail = await response.json().catch(() => null);
        if (!session.signal.aborted) message.textContent = usageFailure(response.status, detail);
        return;
      }
      const report = await response.json();
      const {start, end, worker, database, issues} = report;
      if (session.signal.aborted) return;
      if (![start, end].every(date => typeof date === 'string' && Number.isFinite(Date.parse(date)))) throw Error();
      message.textContent = 'Updated ' + utc(end) + ' UTC';
      results.append(dailyUsage(report), workerPressure(report.pressure), routePanel(session,privateRequest), element('h3', 'CoolCode · Last 24 hours'),
        element('p', utc(start) + ' to ' + utc(end) + ' UTC · Visitor API and the D1 database selected on the metrics Worker.'),
        usageGraphs(report));
      if (counts(worker, ['requests', 'subrequests']) && Array.isArray(worker.outcomes) &&
          worker.outcomes.every(outcome => typeof outcome?.status === 'string' && counts(outcome, ['requests']))) {
        results.append(metrics('Visitor API', [['Worker requests', worker.requests], ['Outbound subrequests', worker.subrequests]]));
        if (worker.outcomes.length) results.append(metrics('Worker requests by execution outcome',
          worker.outcomes.map(row => [row.status, row.requests])));
        results.append(element('p', 'A Worker can finish normally while returning an HTTP error. Outbound subrequests include calls the Worker makes to other services.'));
      } else results.append(element('p', datasetIssue('Worker', issues?.worker)));
      const dbFields = ['readQueries', 'writeQueries', 'rowsRead', 'rowsWritten'];
      if (counts(database, dbFields)) {
        results.append(metrics('Selected D1 database', [['Read queries', database.readQueries],
          ['Write queries', database.writeQueries], ['Rows read', database.rowsRead], ['Rows written', database.rowsWritten]]));
        results.append(element('p', 'One query can read many rows. These figures cover only the selected D1 database. The account totals above include all D1 databases.'));
      } else results.append(element('p', datasetIssue('D1', issues?.database)));
    } catch {
      if (!session.signal.aborted) message.textContent = 'Could not retrieve Cloudflare usage. Check the provider dashboards or Connect live usage below.';
    } finally {
      if (!session.signal.aborted) button.disabled = false;
    }
  }
  panel.addEventListener('toggle', () => { if (panel.open && !started) load(); });
  button.addEventListener('click', load);
  document.querySelector('a[href="#cloudflare"]').addEventListener('click', () => { panel.open = true; });
  if (location.hash === '#cloudflare') panel.open = true;
}
