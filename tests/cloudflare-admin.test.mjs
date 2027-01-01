import test from 'node:test';
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
import companion from '../services/cloudflare-admin/worker.mjs';

const path = 'https://admin.example/admin/cloudflare';
const origin = 'https://coolcode.ca';
const headers = {Origin: origin, Authorization: 'Bearer owner-test-only', 'X-Private-Report': 'do not forward'};

function setup(identity = Response.json({verified: true})) {
  const calls = [], queries = [];
  const env = {
    REPORTS_DATABASE_ID: 'fixed-db',
    COLLECTOR: {async fetch(request) { calls.push(request); return identity; }},
    ANALYTICS_SQL: {async query(input) {
      queries.push(input);
      if (input.query.includes('events.workersInvocations') && !input.params.script) {
        return {data: [{invocations: '17003', scriptName: 'redact'}]};
      }
      if (input.query.includes('events.workersInvocations')) return {data: [
        {status: 'exception', requests: '1', subrequests: 0},
        {status: 'success', requests: 5, subrequests: 3},
      ]};
      if (!input.params.db) return {data: [{batches: 12, rowsRead: '815489', rowsWritten: 68002, privateId: 'redact'}]};
      return {data: [{batches: 1, readQueries: 4, writeQueries: 1, rowsRead: 7, rowsWritten: 2}]};
    }},
  };
  return {env, calls, queries};
}

// Exercise the deployed entry module in Node. Stub only the platform base
// class and remove the loader hook before running the tests.
const hook = registerHooks({
  resolve(specifier, context, next) {
    if (specifier !== 'cloudflare:workers') return next(specifier, context);
    const stub = 'export class WorkerEntrypoint { constructor(ctx, env) { this.env = env; } }';
    return {url: 'data:text/javascript,' + encodeURIComponent(stub), shortCircuit: true};
  },
});
const {default: Metrics} = await import('../services/cloudflare-admin/entry.mjs').finally(() => hook.deregister());

test('service-only RPC reads just account D1 totals since UTC midnight and ignores caller parameters', async t => {
  const {env, calls, queries} = setup();
  const entry = new Metrics({}, env);
  const clock = t.mock.method(Date, 'now', () => Date.parse('2026-12-31T23:59:59.999Z'));
  for (const day of ['2026-12-31', '2027-01-01']) {
    const start = day + 'T00:00:00.000Z', end = new Date(Date.now()).toISOString();
    assert.deepEqual(await entry.d1Usage({db: 'ignore', start: '2020-01-01'}), {
      start, end, rowsRead: 815489, rowsWritten: 68002,
    });
    assert.equal(queries.length, 1);
    const {query, params} = queries.shift();
    assert.deepEqual(params, {start, end});
    assert.match(query, /FROM events\.d1BackendRequest/);
    assert.doesNotMatch(query, /databaseId|GROUP BY|scriptName/i);
    clock.mock.mockImplementation(() => Date.parse('2027-01-01T00:00:00.001Z'));
  }
  for (const url of ['https://admin.example/d1Usage', path + '/d1Usage']) {
    assert.equal((await entry.fetch(new Request(url, {headers}))).status, 404);
  }
  assert.equal(calls.length, 0);
  assert.equal(queries.length, 0);
});

test('service-only RPC refuses malformed measurements and distinguishes an empty interval', async () => {
  const {env} = setup();
  const entry = new Metrics({}, env);
  const row = {batches: 1, rowsRead: 25, rowsWritten: 12};
  for (const data of [null, [], [row, row], [{...row, batches: 0}], [{...row, rowsRead: null}],
      [{...row, rowsWritten: -1}], [{...row, rowsWritten: Number.MAX_SAFE_INTEGER + 1}]]) {
    env.ANALYTICS_SQL.query = () => ({data});
    await assert.rejects(entry.d1Usage());
  }
  env.ANALYTICS_SQL.query = () => ({data: [{batches: 0, rowsRead: null, rowsWritten: null}]});
  const measured = await entry.d1Usage();
  assert.equal(measured.rowsWritten, 0);
  assert.equal(measured.rowsRead, 0);
  env.ANALYTICS_SQL.query = () => { throw Error('private provider details'); };
  await assert.rejects(entry.d1Usage(), {message: 'query_failed'});
  delete env.ANALYTICS_SQL;
  await assert.rejects(entry.d1Usage(), {message: 'analytics_binding_missing'});
});

test('authenticated GET queries the fixed script and database over the same 24 hours', async () => {
  const {env, calls, queries} = setup();
  const response = await new Metrics({}, env).fetch(new Request(path, {headers}));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('Cache-Control'), 'no-store');
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), origin);
  const data = await response.json();
  assert.deepEqual(data.worker, {requests: 6, subrequests: 3,
    outcomes: [{status: 'success', requests: 5}, {status: 'exception', requests: 1}]});
  assert.deepEqual(data.database, {readQueries: 4, writeQueries: 1, rowsRead: 7, rowsWritten: 2});
  assert.equal(Date.parse(data.end) - Date.parse(data.start), 86400000);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'https://coolcode-visitor-api.jeffdyer.workers.dev/admin/verify-owner');
  assert.equal(calls[0].method, 'GET');
  assert.equal(calls[0].redirect, 'manual');
  assert.deepEqual(Object.fromEntries(calls[0].headers), {authorization: headers.Authorization, origin});
  assert.equal(queries.length, 5);
  const recent = queries.pop();
  assert.match(recent.query, /toStartOfMinute/);
  assert.match(recent.query, /countIf\(scriptName = 'coolcode-visitor-api'\)/);
  assert.doesNotMatch(recent.query, /clientIp|userAgent|url|databaseId/i);
  assert.equal(Date.parse(recent.params.end) - Date.parse(recent.params.start), 3600000);
  assert.equal(Date.parse(recent.params.end), Math.floor(Date.parse(data.end)/60000)*60000 - 120000);
  for (const {query, params} of queries) {
    assert.match(query, /timestamp >= \$start AND timestamp < \$end/);
    assert.equal(params.start, params.db || params.script ? data.start : data.account.start);
    assert.equal(params.end, data.end);
    assert.doesNotMatch(JSON.stringify(params), /owner-test-only/);
    assert.doesNotMatch(query, /accountTag/);
  }
  assert.equal(queries[0].params.script, 'coolcode-visitor-api');
  assert.equal(queries[1].params.db, env.REPORTS_DATABASE_ID);
  assert.deepEqual(data.account, {start: data.end.slice(0, 10) + 'T00:00:00.000Z', end: data.end,
    rowsRead: 815489, rowsWritten: 68002});
  assert.deepEqual(queries[2].params, {start: data.account.start, end: data.end});
  assert.match(queries[2].query, /FROM events\.d1BackendRequest/);
  assert.doesNotMatch(queries[2].query, /databaseId|GROUP BY|scriptName/i);
  assert.deepEqual(queries[3].params, queries[2].params);
  assert.match(queries[3].query, /COUNT\(\*\) AS invocations\s+FROM events\.workersInvocations/);
  assert.doesNotMatch(queries[3].query, /databaseId|GROUP BY|scriptName/i);
  assert.deepEqual(data.accountWorkers, {start: data.account.start, end: data.end, invocations: 17003});
  assert.doesNotMatch(JSON.stringify(data), /fixed-db|redact/);
});

test('account allowance resets at UTC midnight independently of the rolling reporting window', async t => {
  const now = t.mock.method(Date, 'now', () => Date.parse('2026-12-31T23:59:59.999Z'));
  for (const day of ['2026-12-31', '2027-01-01']) {
    const {env, queries} = setup();
    const data = await (await companion.fetch(new Request(path, {headers}), env)).json();
    assert.equal(data.account.start, day + 'T00:00:00.000Z');
    assert.equal(queries[2].params.start, data.account.start);
    assert.equal(data.accountWorkers.start, data.account.start);
    assert.equal(data.accountWorkers.end, data.end);
    assert.equal(data.account.end, new Date(Date.now()).toISOString());
    assert.equal(Date.parse(data.end) - Date.parse(data.start), 86400000);
    now.mock.mockImplementation(() => Date.parse('2027-01-01T00:00:00.001Z'));
  }
});

test('path, method, origin, sign-in and preflight checks run before the collector', async () => {
  const {env, calls, queries} = setup();
  for (const [url, init, expected] of [
    [path + '?script=untrusted', {headers}, 404], [path + '/other', {headers}, 404],
    [path, {headers, method: 'POST'}, 405], [path, {headers: {Origin: origin}}, 401],
    [path, {headers: {Origin: origin, Authorization: 'test'}}, 401],
    [path, {headers: {...headers, Origin: 'https://example.org'}}, 403],
    [path, {headers: {Origin: origin}, method: 'OPTIONS'}, 204],
  ]) {
    const response = await companion.fetch(new Request(url, init), env);
    assert.equal(response.status, expected);
    if (expected === 403) assert.equal(response.headers.get('Access-Control-Allow-Origin'), null);
  }
  assert.equal(calls.length, 0);
  assert.equal(queries.length, 0);
});

test('owner check failures never trigger analytics or forward private response content', async () => {
  for (const [reply, status] of [
    [new Response('upstream private text', {status: 401}), 401],
    [Response.redirect('https://example.invalid/', 302), 503],
    [new Response('upstream private text', {status: 403}), 403],
    [new Response('upstream private text', {status: 429}), 429],
    [new Response('upstream private text', {status: 500}), 503],
    [new Response('upstream private text'), 503], [Response.json({tools: [], experiments: []}), 503],
    [Response.json({verified: false}), 503], [Response.json({verified: 'true'}), 503],
  ]) {
    const {env, queries} = setup(reply);
    const response = await companion.fetch(new Request(path, {headers}), env);
    assert.equal(response.status, status);
    assert.equal(queries.length, 0);
    const data = await response.json();
    if (status === 503) assert.equal(data.code, 'owner_verification_unavailable');
    assert.doesNotMatch(JSON.stringify(data), /upstream private text|example\.invalid/);
  }
});

test('partial analytics leave only the failed metric group unavailable', async () => {
  for (const failed of ['worker', 'database', 'account', 'accountWorkers']) {
    const {env} = setup();
    const original = env.ANALYTICS_SQL.query;
    env.ANALYTICS_SQL.query = input => {
      const group = input.params.script ? 'worker' : input.params.db ? 'database' :
        input.query.includes('workersInvocations') ? 'accountWorkers' : 'account';
      if (group === failed) {
        throw Error('secret SQL error');
      }
      return original(input);
    };
    const response = await companion.fetch(new Request(path, {headers}), env);
    const data = await response.json();
    assert.equal(response.status, 200);
    assert.equal(data[failed], null);
    assert.deepEqual(data.issues, {[failed]: 'query_failed'});
    assert.ok(data[failed === 'worker' ? 'database' : 'worker']);
    if (failed !== 'account') assert.equal(data.account.rowsWritten, 68002);
    if (failed !== 'accountWorkers') assert.equal(data.accountWorkers.invocations, 17003);
    assert.doesNotMatch(JSON.stringify(data), /secret SQL error/);
  }
});

test('account totals can stand alone when both rolling series fail', async () => {
  const {env} = setup();
  delete env.REPORTS_DATABASE_ID;
  const original = env.ANALYTICS_SQL.query;
  env.ANALYTICS_SQL.query = input => {
    if (input.params.script) throw Error('provider details');
    return original(input);
  };
  const response = await companion.fetch(new Request(path, {headers}), env);
  assert.equal(response.status, 200);
  const data = await response.json();
  assert.equal(data.account.rowsWritten, 68002);
  assert.deepEqual(data.issues, {worker: 'query_failed', database: 'database_id_missing'});
});

test('missing, contradictory or malformed account data never becomes a false zero', async () => {
  const row = {batches: 1, rowsRead: 0, rowsWritten: 11};
  for (const rows of [[], [row, row], [{...row, batches: 0}], [{...row, rowsRead: null}], [{...row, rowsWritten: -1}]]) {
    const {env} = setup();
    const original = env.ANALYTICS_SQL.query;
    env.ANALYTICS_SQL.query = input => input.params.db || input.params.script ? original(input) : {data: rows};
    const data = await (await companion.fetch(new Request(path, {headers}), env)).json();
    assert.equal(data.account, null);
    assert.equal(data.issues.account, 'invalid_result');
    assert.equal(data.database.rowsWritten, 2);
  }
});

test('an account-wide invocation count can survive independently and rejects broken measurements', async () => {
  for (const rows of [[], [{invocations: -1}], [{invocations: null}], [{invocations: 1}, {invocations: 2}], [{invocations: 0}]]) {
    const {env} = setup();
    env.ANALYTICS_SQL.query = ({query}) => {
      if (query.includes('AS invocations')) return {data: rows};
      throw Error('private details');
    };
    const response = await companion.fetch(new Request(path, {headers}), env);
    const data = await response.json();
    if (rows[0]?.invocations === 0) {
      assert.equal(response.status, 200);
      assert.equal(data.accountWorkers.invocations, 0);
      assert.equal(data.account, null);
    } else {
      assert.equal(response.status, 503);
      assert.equal(data.issues.accountWorkers, 'invalid_result');
    }
  }
});

test('empty time windows are distinguishable from missing or invalid metrics', async () => {
  const {env} = setup();
  env.ANALYTICS_SQL.query = async input => input.query.includes('events.workersInvocations')
    ? {data: []} : {data: [{batches: '0', rowsRead: null, rowsWritten: null, readQueries: 0, writeQueries: 0}]};
  const empty = await (await companion.fetch(new Request(path, {headers}), env)).json();
  assert.equal(empty.worker.requests, 0);
  assert.equal(empty.database.rowsRead, 0);
  assert.equal(empty.account.rowsWritten, 0);
  assert.equal(empty.account.rowsRead, 0);
  const incomplete = setup().env;
  incomplete.ANALYTICS_SQL.query = async () => ({data: [{requests: null, rowsRead: null}]});
  const failed = await companion.fetch(new Request(path, {headers}), incomplete);
  assert.equal(failed.status, 503);
  assert.deepEqual(await failed.json(), {code:'analytics_unavailable', error: 'Cloudflare analytics are unavailable.',
    issues:{worker:'invalid_result', database:'invalid_result', account:'invalid_result', accountWorkers:'invalid_result'}});
});

test('reports missing bindings and retryable errors only after checking the owner', async () => {
  const {env, calls} = setup();
  delete env.ANALYTICS_SQL;
  delete env.REPORTS_DATABASE_ID;
  const response = await companion.fetch(new Request(path, {headers}), env);
  assert.equal(response.status, 503);
  assert.equal(calls.length, 1);
  assert.deepEqual((await response.json()).issues, {worker:'analytics_binding_missing', database:'database_id_missing',
    account:'analytics_binding_missing', accountWorkers:'analytics_binding_missing'});
  const second = setup().env;
  second.ANALYTICS_SQL.query = async () => { throw Object.assign(Error('private provider detail'), {retryable: true}); };
  const data = await (await companion.fetch(new Request(path, {headers}), second)).json();
  assert.deepEqual(data.issues, {worker:'query_retryable', database:'query_retryable', account:'query_retryable',
    accountWorkers:'query_retryable'});
  assert.doesNotMatch(JSON.stringify(data), /private provider detail/);
});

test('hourly usage covers exactly the reporting interval including empty and partial hours', async t => {
  t.mock.method(Date, 'now', () => Date.parse('2026-12-23T13:47:01.900Z'));
  const {env} = setup();
  const first = Date.parse('2026-12-22T13:00:00Z') / 1000;
  const last = first + 24 * 3600;
  let calls = 0;
  env.ANALYTICS_SQL.query = async ({query, params}) => {
    if (!params.db && !params.script) return {data: [{batches: 1, rowsRead: 20, rowsWritten: 7}]};
    calls++;
    assert.match(query, /toStartOfInterval\(timestamp, INTERVAL '1' HOUR\)/);
    assert.match(query, /GROUP BY bucket/);
    return {data: query.includes('workersInvocations') ? [
      {bucket:last,status:'success',requests:7,subrequests:2},
      {bucket:first,status:'success',requests:'13',subrequests:'4'},
      {bucket:String(first),status:'clientDisconnected',requests:1,subrequests:0},
    ] : [{bucket:last,batches:2,readQueries:'20',writeQueries:1,rowsRead:1863,rowsWritten:'6'},
         {bucket:first,batches:1,readQueries:1,writeQueries:0,rowsRead:50,rowsWritten:0}]};
  };
  const data = await (await companion.fetch(new Request(path,{headers}),env)).json();
  assert.equal(calls,2);
  assert.deepEqual(data.worker,{requests:21,subrequests:6,
    outcomes:[{status:'success',requests:20},{status:'clientDisconnected',requests:1}]});
  assert.deepEqual(data.database,{readQueries:21,writeQueries:1,rowsRead:1913,rowsWritten:6});
  for (const points of Object.values(data.hourly)) {
    assert.equal(points.length,25);
    assert.equal(points[0].start,data.start);
    assert.equal(points[0].end,'2026-12-22T14:00:00.000Z');
    assert.equal(points.at(-1).end,data.end);
    assert.ok(points.slice(1).every((p,i)=>p.start===points[i].end));
  }
  assert.equal(data.hourly.worker[0].requests,14);
  assert.equal(data.hourly.worker[1].requests,0);
  assert.deepEqual(data.hourly.worker[1].outcomes,[]);
  assert.equal(data.hourly.database[1].rowsRead,0);
  assert.equal(data.hourly.database.at(-1).rowsRead,1863);
});

test('a rejected grouping or malformed hour falls back to fixed 24-hour totals', async t => {
  t.mock.method(Date, 'now', () => Date.parse('2026-12-23T14:00:00Z'));
  const {env} = setup();
  const original = env.ANALYTICS_SQL.query;
  env.ANALYTICS_SQL.query = input => {
    if (!input.query.includes('GROUP BY bucket')) return original(input);
    if (input.query.includes('workersInvocations')) throw Error('do not disclose');
    return {data: [{bucket:0,batches:1,readQueries:0,writeQueries:0,rowsRead:900,rowsWritten:0}]};
  };
  const data = await (await companion.fetch(new Request(path,{headers}),env)).json();
  assert.deepEqual(data.hourly,{worker:null,database:null});
  assert.equal(data.worker.requests,6);
  assert.equal(data.database.rowsRead,7);
  assert.doesNotMatch(JSON.stringify(data),/do not disclose/);
});

test('no measured activity still yields 24 full hours at an exact boundary', async t => {
  t.mock.method(Date, 'now', () => Date.parse('2026-12-23T14:00:00Z'));
  const {env} = setup();
  env.ANALYTICS_SQL.query = () => ({data:[]});
  const data = await (await companion.fetch(new Request(path,{headers}),env)).json();
  assert.equal(data.hourly.worker.length,24);
  assert.equal(data.hourly.database.length,24);
  assert.ok(data.hourly.database.every(p=>p.rowsWritten===0));
});

test('the busiest minutes distinguish the visitor API at SIN from activity across the account', async t => {
  t.mock.method(Date, 'now', () => Date.parse('2027-01-01T00:03:45Z'));
  const {env} = setup();
  const start = Date.parse('2026-12-31T23:01:00Z'), bucket = start / 1000;
  const original = env.ANALYTICS_SQL.query;
  const read = async rows => {
    env.COLLECTOR.fetch = async () => Response.json({verified:true});
    env.ANALYTICS_SQL.query = input => input.query.includes('coloCode') ? {data:rows} : original(input);
    return (await companion.fetch(new Request(path,{headers}),env)).json();
  };
  const sample = {bucket,coloCode:'SIN',calls:'10',visitor:9,hidden:'private'};
  const data = await read([sample, {bucket,coloCode:'YVR',calls:4,visitor:'3'},
    {bucket:bucket+59*60,coloCode:'YVR',calls:2,visitor:2}]);
  assert.equal(data.pressure.start,start);
  assert.equal(data.pressure.end,start+3600000);
  assert.deepEqual(data.pressure.minutes[0],{account:14,visitor:12,singapore:9});
  assert.deepEqual(data.pressure.minutes[1],{account:0,visitor:0,singapore:0});
  assert.deepEqual(data.pressure.minutes[59],{account:2,visitor:2,singapore:0});
  assert.deepEqual(data.pressure.locations,[{code:'SIN',calls:9},{code:'YVR',calls:5}]);
  assert.doesNotMatch(JSON.stringify(data),/private/);
  for (const rows of [[],[sample,sample],[{...sample,visitor:11}],[{...sample,visitor:null}],
      [{...sample,coloCode:'secret'}],[{...sample,bucket:bucket+1}],[{...sample,bucket:bucket+3600}],
      Array(4097).fill(sample)]) {
    const report = await read(rows);
    assert.equal(report.pressure,null);
    assert.equal(report.worker.requests,6);
  }
});
