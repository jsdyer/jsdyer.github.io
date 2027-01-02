import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';
import {archiveResources} from '../services/cloudflare-edge/resource.mjs';
import {publicHistory} from '../services/cloudflare-edge/collector.mjs';

const schema = await readFile(new URL('../services/cloudflare-edge/schema.sql', import.meta.url), 'utf8');
const now = Date.parse('2026-12-25T02:00:00Z');
const hour = 3600000, minute = 60000, day = 24 * hour;
const expected = 'abcd1111-1111-1111-1111-111111111111';
const other = 'abcd2222-2222-2222-2222-222222222222';
const outage = 'abcd3333-3333-3333-3333-333333333333';

function setup(t) {
  // No real UUIDs or data are needed.
  const digest = crypto.subtle.digest.bind(crypto.subtle);
  const fixtures = new Map([
    [expected, 'f135a58873f3dc84cafcc43d30c0e0e8fa6b9ebc5884aa704def84a1c643f7e7'],
    [outage, '708a161f0fb5ab0a8b2424db7ff20b19135e41990d8ae1fee73c217fddb65444'],
  ]);
  t.mock.method(crypto.subtle, 'digest', (algorithm, bytes) => {
    const value = algorithm === 'SHA-256' && fixtures.get(new TextDecoder().decode(bytes));
    return value ? Buffer.from(value, 'hex') : digest(algorithm, bytes);
  });
  const sqlite = new DatabaseSync(':memory:');
  sqlite.exec(schema);
  t.after(() => sqlite.close());
  const storage = new Map(), queries = [];
  const sample = {
    ids: [{databaseId: other}, {databaseId: expected}],
    db: [{batches: '5', readQueries: '3', writeQueries: 2, rowsRead: 10, rowsWritten: '0'}],
    worker: [{invocations: 29, subrequests: '50'}],
  };
  const env = {
    ARCHIVE: {prepare(sql) {
      const statement = sqlite.prepare(sql);
      return {bind(...args) { return {
        all: () => ({results: statement.all(...args)}), run: () => statement.run(...args),
      }; }};
    }},
    ANALYTICS_SQL: {async query({query, params}) {
      const key = query.includes('GROUP BY databaseId') ? 'ids' :
        query.includes('events.workersInvocations') ? 'worker' : 'db';
      queries.push({query, params, key});
      if (sample[key] instanceof Error) throw sample[key];
      return {data: sample[key]};
    }},
  };
  const tick = (time, state = storage) => archiveResources(env,
    {get: key => state.get(key), put: (key, value) => state.set(key, value)}, time);
  const rows = () => sqlite.prepare('SELECT * FROM edge_resource_days ORDER BY day DESC').all();
  const changes = () => sqlite.prepare('SELECT total_changes() n').get().n;
  return {env, storage, sample, queries, tick, rows, changes};
}

test('one private reading per closed UTC day, seven-day catchup and no public projection', async t => {
  const {env, storage, queries, tick, rows, changes} = setup(t);
  await tick(now - hour - 1);
  assert.equal(queries.length, 0);
  await tick(now);
  await tick(now + 9 * minute);
  assert.equal(queries.length, 3);
  for (const {key, query, params} of queries) {
    assert.equal(params.start, '2026-12-24T00:00:00.000Z');
    assert.equal(params.end, '2026-12-25T00:00:00.000Z');
    assert.match(query, /timestamp >= \$start AND timestamp < \$end/);
    if (key === 'ids') {
      assert.match(query, /^SELECT databaseId FROM events\.d1BackendRequest/);
      assert.doesNotMatch(query, /SUM|COUNT/);
    } else if (key === 'db') {
      assert.match(query, /databaseId = \$db/);
      assert.equal(params.db, expected);
    } else {
      assert.match(query, /scriptName = \$script/);
      assert.equal(params.script, 'coolcode-visitor-api');
    }
  }
  assert.deepEqual({...rows()[0]}, {
    day: '2026-12-24', captured_ms: now, batches: 5, read_queries: 3, write_queries: 2,
    rows_read: 10, rows_written: 0, invocations: 29, subrequests: 50,
  });
  for (let i = 1; i <= 8; i++) await tick(now + i * 10 * minute);
  assert.equal(queries.length, 7 * 3);
  assert.equal(changes(), 7);
  assert.equal(rows().at(-1).day, '2026-12-18');
  assert.doesNotMatch(JSON.stringify([rows(), [...storage]]), /abcd|coolcode|databaseId/);
  assert.deepEqual((await publicHistory(env.ARCHIVE, now)).days, []);
  await tick(now + day);
  assert.equal(rows().length, 8);
  assert.equal(changes(), 8);
  assert.equal(rows()[0].day, '2026-12-25');
});

test('closed UTC days select one D1 source even when catching up across the handoff', async t => {
  const {sample, queries, tick, rows} = setup(t);
  const fourth = Date.parse('2027-01-04T02:00Z');
  sample.ids = [{databaseId: expected}, {databaseId: outage}];
  await tick(fourth);
  sample.ids.reverse();
  await tick(fourth + 10 * minute);
  assert.deepEqual(queries.filter(q => q.key === 'db').map(q => [q.params.start, q.params.db]), [
    ['2027-01-03T00:00:00.000Z', outage],
    ['2027-01-02T00:00:00.000Z', expected],
  ]);
  assert.deepEqual(rows().map(row => row.day), ['2027-01-03','2027-01-02']);
});

test('old D1 activity cannot fill a missing emergency reading or suppress Worker measurements', async t => {
  const {sample, queries, tick, rows} = setup(t);
  const fourth = Date.parse('2027-01-04T02:00Z');
  await tick(fourth);
  assert.equal(rows()[0].rows_read, null);
  assert.equal(rows()[0].invocations, 29);
  assert.deepEqual(queries.map(q => q.key), ['ids', 'worker']);
  sample.ids.push({databaseId:outage});
  await tick(fourth + 6 * hour);
  assert.equal(queries.at(-1).params.db, outage);
  assert.equal(rows()[0].rows_read, 10);
});

test('a different database cannot supply totals, and only missing data is retried', async t => {
  const {sample, queries, tick, rows, changes} = setup(t);
  sample.ids = [{databaseId: other}, {databaseId:'malformed'}];
  await tick(now);
  assert.deepEqual(queries.map(x => x.key), ['ids', 'worker']);
  assert.equal(rows()[0].batches, null);
  assert.equal(rows()[0].rows_read, null);
  assert.equal(rows()[0].invocations, 29);
  sample.ids = [{databaseId: expected}];
  sample.worker = new Error('private');
  await tick(now + 6 * hour);
  assert.deepEqual(queries.map(x => x.key), ['ids', 'worker', 'ids', 'db']);
  assert.equal(rows()[0].rows_read, 10);
  assert.equal(rows()[0].invocations, 29);
  assert.equal(changes(), 2);
});

test('invalid and unavailable feeds leave gaps, a retry cannot overwrite successful totals', async t => {
  const {sample, tick, rows, storage, changes} = setup(t);
  const {db, worker} = sample;
  sample.db = [{...db[0], rowsWritten: -20}];
  sample.worker = new Error('private');
  await tick(now);
  assert.equal(rows().length, 0);
  assert.doesNotMatch(JSON.stringify([...storage]), /private/);
  sample.db = db;
  await tick(now + 6 * hour);
  assert.equal(rows()[0].batches, 5);
  assert.equal(rows()[0].invocations, null);
  sample.db = [{...db[0], rowsRead: 9001}];
  sample.worker = worker;
  await Promise.all([tick(now + 12 * hour, new Map()), tick(now + 12 * hour, new Map())]);
  assert.equal(changes(), 2);
  assert.equal(rows()[0].rows_read, 10);
  assert.equal(rows()[0].invocations, 29);
});

test('an absent binding or table does not hammer analytics', async t => {
  const {env, tick, queries} = setup(t);
  const sql = env.ANALYTICS_SQL;
  env.ANALYTICS_SQL = null;
  await tick(now);
  env.ANALYTICS_SQL = sql;
  env.ARCHIVE.prepare = () => { throw Error('private'); };
  await assert.rejects(tick(now), /^Error: Resource history unavailable$/);
  await tick(now + hour);
  assert.equal(queries.length, 0);
});
