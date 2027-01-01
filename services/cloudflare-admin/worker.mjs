const origin = 'https://coolcode.ca';
const ownerCheck = 'https://coolcode-visitor-api.jeffdyer.workers.dev/admin/verify-owner';

// Roll up outcomes and D1 activity on Cloudflare. Keep the aggregate-only
// statements available if a dataset does not support time grouping.
const hour = "toUnixTimestamp(toStartOfInterval(timestamp, INTERVAL '1' HOUR)) AS bucket, ";
const workerQuery = grouped => `SELECT ${grouped ? hour : ''}status, COUNT(*) AS requests, SUM(subrequests) AS subrequests
  FROM events.workersInvocations
  WHERE timestamp >= $start AND timestamp < $end AND scriptName = $script
  GROUP BY ${grouped ? 'bucket, ' : ''}status`;
const databaseQuery = grouped => `SELECT ${grouped ? hour : ''}COUNT(*) AS batches, SUM(readQueries) AS readQueries,
  SUM(writeQueries) AS writeQueries, SUM(rowsRead) AS rowsRead, SUM(rowsWritten) AS rowsWritten
  FROM events.d1BackendRequest
  WHERE timestamp >= $start AND timestamp < $end AND databaseId = $db${grouped ? ' GROUP BY bucket' : ''}`;

// Ask for separate account totals without selecting database or script names.
// Worker invocations are an activity estimate, not a billing statement.
async function workerActivity(env, start, end) {
  const rows = await readRows(env, `SELECT COUNT(*) AS invocations
    FROM events.workersInvocations
    WHERE timestamp >= $start AND timestamp < $end`, {start, end});
  if (rows.length !== 1) throw new MetricFailure('invalid_result');
  return {start, end, invocations: count(rows[0].invocations)};
}

// A single grouped query compares the visitor API with the entire account.
// Leave two minutes for analytics ingestion. Reject a capped or malformed result
// rather than presenting an incomplete hour as a fall in demand.
async function pressure(env, now) {
  const end = Math.floor(now / 60000) * 60000 - 120000, start = end - 3600000;
  const rows = await readRows(env, `SELECT toUnixTimestamp(toStartOfMinute(timestamp)) AS bucket,
    coloCode, COUNT(*) AS calls, countIf(scriptName = 'coolcode-visitor-api') AS visitor
    FROM events.workersInvocations
    WHERE timestamp >= $start AND timestamp < $end
    GROUP BY toStartOfMinute(timestamp), coloCode LIMIT 4097`,
    {start:new Date(start).toISOString(), end:new Date(end).toISOString()});
  if (!rows.length || rows.length > 4096) return null;
  const minutes = Array.from({length:60}, () => ({account:0, visitor:0, singapore:0}));
  const offices = new Map(), seen = new Set();
  for (const row of rows) {
    const offset = (count(row.bucket) * 1000 - start) / 60000;
    const minute = minutes[offset];
    const office = row.coloCode;
    if (!minute || typeof office !== 'string' || !/^[A-Z]{3}$/.test(office)) return null;
    const key = offset + '-' + office;
    if (seen.has(key)) return null;
    seen.add(key);
    const total = count(row.calls), visitor = count(row.visitor);
    if (!total || visitor > total) return null;
    minute.account = count(minute.account + total);
    minute.visitor += visitor;
    if (office === 'SIN') minute.singapore += visitor;
    if (visitor) offices.set(office, count((offices.get(office) || 0) + visitor));
  }
  const locations = Array.from(offices, ([code,calls]) => ({code,calls}))
    .sort((a,b) => b.calls - a.calls || a.code.localeCompare(b.code)).slice(0,5);
  return {start,end,minutes,locations};
}

const midnightUTC = end => end.slice(0, 10) + 'T00:00:00.000Z';

export async function accountUsage(env, end) {
  const start = midnightUTC(end);
  const rows = await readRows(env, `SELECT COUNT(*) AS batches,
    SUM(rowsRead) AS rowsRead, SUM(rowsWritten) AS rowsWritten
    FROM events.d1BackendRequest
    WHERE timestamp >= $start AND timestamp < $end`, {start, end});
  if (rows.length !== 1) throw new MetricFailure('invalid_result');
  const row = rows[0], batches = count(row.batches);
  const sum = value => batches === 0 && value === null ? 0 : count(value);
  const rowsRead = sum(row.rowsRead), rowsWritten = sum(row.rowsWritten);
  if (!batches && (rowsRead || rowsWritten)) throw new MetricFailure('invalid_result');
  return {start, end, rowsRead, rowsWritten};
}

function reply(request, status, data) {
  const headers = new Headers({
    'Cache-Control': 'no-store', 'Vary': 'Origin', 'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer', 'Content-Type': 'application/json; charset=utf-8',
  });
  if (request.headers.get('Origin') === origin) {
    headers.set('Access-Control-Allow-Origin', origin);
    headers.set('Access-Control-Allow-Methods', 'GET, OPTIONS');
    headers.set('Access-Control-Allow-Headers', 'Authorization');
  }
  return new Response(data === null ? null : JSON.stringify(data), {status, headers});
}

async function verifyOwner(env, authorization) {
  try {
    const response = await env.COLLECTOR.fetch(new Request(ownerCheck, {
      headers: {Origin: origin, Authorization: authorization}, redirect: 'manual',
      signal: AbortSignal.timeout(12000),
    }));
    if (response.status === 401 || response.status === 403) return response.status;
    if (response.status === 429) return 429;
    if (response.status !== 200 || !response.headers.get('Content-Type')?.includes('application/json')) return 503;
    const data = await response.json();
    return data?.verified === true ? 200 : 503;
  } catch {
    return 503;
  }
}

class MetricFailure extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}

async function readRows(env, query, params) {
  if (typeof env.ANALYTICS_SQL?.query !== 'function') throw new MetricFailure('analytics_binding_missing');
  let result;
  try {
    result = await env.ANALYTICS_SQL.query({query, params});
  } catch (error) {
    throw new MetricFailure(error?.retryable === true ? 'query_retryable' : 'query_failed');
  }
  if (!Array.isArray(result?.data)) throw new MetricFailure('invalid_result');
  return result.data;
}

function count(value) {
  if (typeof value === 'string' && /^\d+$/.test(value)) value = Number(value);
  if (!Number.isSafeInteger(value) || value < 0) throw Error('Invalid count');
  return value;
}

function workerTotals(rows) {
  let requests = 0, subrequests = 0;
  const statuses = new Map();
  for (const row of rows) {
    if (typeof row.status !== 'string' || !row.status) throw Error('Missing outcome');
    const total = count(row.requests);
    requests += total;
    subrequests += count(row.subrequests);
    statuses.set(row.status, (statuses.get(row.status) || 0) + total);
  }
  const outcomes = [...statuses].map(([status, requests]) => ({status, requests}));
  outcomes.sort((a, b) => b.requests - a.requests || a.status.localeCompare(b.status));
  return {requests: count(requests), subrequests: count(subrequests), outcomes};
}

function databaseTotals(rows) {
  const totals = {readQueries:0, writeQueries:0, rowsRead:0, rowsWritten:0};
  for (const row of rows) {
    const batches = count(row.batches);
    for (const field of Object.keys(totals)) {
      const value = batches === 0 && row[field] === null ? 0 : count(row[field]);
      totals[field] = count(totals[field] + value);
    }
  }
  return totals;
}

function splitHours(rows, params, summarize) {
  const start = Date.parse(params.start), end = Date.parse(params.end);
  const ms = 3600000;
  const buckets = new Map();
  for (let t = Math.floor(start / ms) * ms; t < end; t += ms) buckets.set(t, []);
  for (const row of rows) {
    const t = count(row.bucket) * 1000;
    const bucket = buckets.get(t);
    if (!bucket || bucket.some(item => item.status === row.status)) throw Error('Invalid hour');
    bucket.push(row);
  }
  return Array.from(buckets, ([time, group]) => ({
    start: new Date(Math.max(start, time)).toISOString(),
    end: new Date(Math.min(end, time + ms)).toISOString(),
    ...summarize(group),
  }));
}

async function metrics(env, query, params, summarize) {
  if (query === databaseQuery && !params.db) throw new MetricFailure('database_id_missing');
  try {
    const rows = await readRows(env, query(true), params);
    // A successful GROUP BY with no events is a measured zero. Only complete
    // responses are expanded to UTC hours, with both window edges clipped.
    if (!rows.length || rows.some(row => row.bucket != null)) {
      return {total:summarize(rows), series:splitHours(rows, params, summarize)};
    }
    // An aggregate-only response has no time dimension to chart.
    if (query !== databaseQuery || rows.length === 1) return {total:summarize(rows)};
  } catch (error) {
    if (error instanceof MetricFailure && error.code !== 'query_failed') throw error;
  }
  const rows = await readRows(env, query(false), params);
  if (query === databaseQuery && rows.length !== 1) throw new MetricFailure('invalid_result');
  return {total:summarize(rows)};
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== '/admin/cloudflare' || url.search) return reply(request, 404, {error: 'Not found.'});
    if (request.headers.get('Origin') !== origin) return reply(request, 403, {error: 'Origin denied.'});
    if (request.method === 'OPTIONS') return reply(request, 204, null);
    if (request.method !== 'GET') return reply(request, 405, {error: 'Method not allowed.'});
    const authorization = request.headers.get('Authorization');
    if (!/^Bearer [^\s,]+$/i.test(authorization || '')) return reply(request, 401, {error: 'Owner sign-in required.'});
    const access = await verifyOwner(env, authorization);
    if (access === 503) return reply(request, access, {code: 'owner_verification_unavailable', error: 'Owner verification unavailable.'});
    if (access !== 200) return reply(request, access,
      {error: access === 429 ? 'Too many owner verification requests.' : 'Owner access denied.'});

    const now = Date.now();
    const start = new Date(now - 86400000).toISOString(), end = new Date(now).toISOString();
    const [worker, database, account, accountWorkers, recent] = await Promise.allSettled([
      metrics(env, workerQuery, {start, end, script:'coolcode-visitor-api'}, workerTotals),
      metrics(env, databaseQuery, {start, end, db:env.REPORTS_DATABASE_ID}, databaseTotals),
      accountUsage(env, end),
      workerActivity(env, midnightUTC(end), end),
      pressure(env, now),
    ]);
    const issues = {};
    const groups = {worker, database, account, accountWorkers};
    for (const [name, group] of Object.entries(groups)) {
      if (group.status === 'rejected') {
        issues[name] = group.reason instanceof MetricFailure ? group.reason.code : 'invalid_result';
      }
    }
    if (Object.values(groups).every(group => group.status === 'rejected')) {
      return reply(request, 503, {code: 'analytics_unavailable', error: 'Cloudflare analytics are unavailable.', issues});
    }
    return reply(request, 200, {start, end, ...(Object.keys(issues).length ? {issues} : {}),
      worker: worker.value?.total ?? null, database: database.value?.total ?? null, account: account.value ?? null,
      accountWorkers: accountWorkers.value ?? null, pressure:recent.value ?? null,
      hourly: {worker:worker.value?.series ?? null, database:database.value?.series ?? null}});
  },
};
