import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {d1} from './sqlite.mjs';
import preview from '../preview-counter/worker.mjs';

const read = file => readFileSync(new URL('../cloudflare-visitor/' + file, import.meta.url), 'utf8');
const {default: worker} = await import('data:text/javascript;base64,' + Buffer.from(read('worker.js')).toString('base64'));

function fixture(t) {
  const sql = new DatabaseSync(':memory:');
  t.after(() => sql.close());
  return {sql, db:d1(sql)};
}

test('Worker queries preserve values, aliases, binding reuse and D1 empty results', async t => {
  const {db} = fixture(t);
  const query = db.prepare('SELECT ?1 AS x, ?2 AS y, ?1 AS z, typeof(?1) AS kind');
  const first = query.bind(123, 'a');
  const second = query.bind(0, null);
  assert.deepEqual(await first.first(), {x:123, y:'a', z:123, kind:'integer'});
  assert.deepEqual(await second.all(), {success:true, results:[{x:0, y:null, z:0, kind:'integer'}]});
  assert.equal(await second.first('x'), 0);
  assert.equal(await first.first('y'), 'a');
  assert.deepEqual(await first.raw({columnNames:true}), [['x','y','z','kind'],[123,'a',123,'integer']]);
  assert.deepEqual(await db.prepare('SELECT ? AS a, ? AS a').bind(2,3).raw(), [[2,3]]);
  assert.equal(await db.prepare('SELECT 1 WHERE 0').first(), null);
  await assert.rejects(first.first('unknown'), /column/);
  for (const v of [undefined, {}, Infinity, NaN, 2**53]) assert.throws(() => query.bind(v), TypeError);
});

test('batch compiles lazily, preserves RETURNING rows and cannot escape an outer rollback', async t => {
  const {sql,db} = fixture(t);
  sql.exec('BEGIN IMMEDIATE');
  const insert = db.prepare('INSERT INTO seen(id) VALUES(?) RETURNING id');
  const [, {results}] = await db.batch([
    db.prepare('CREATE TABLE seen(id INTEGER PRIMARY KEY)'), insert.bind(1)
  ]);
  assert.deepEqual(results,[{id:1}]);
  await assert.rejects(db.batch([insert.bind(2), insert.bind(1)]), /UNIQUE/);
  await assert.rejects(db.batch([insert.bind(3), d1(sql).prepare('SELECT 1')]), /binding/);
  assert.deepEqual(await db.prepare('SELECT id FROM seen').raw(), [[1]]);
  assert.equal(sql.isTransaction,true);
  sql.exec('ROLLBACK');
  assert.equal(await db.prepare("SELECT name FROM sqlite_master WHERE name='seen'").first(),null);
  await assert.rejects(db.batch([db.prepare('CREATE TABLE seen(id)'), db.prepare('SELECT * FROM absent')]));
  assert.equal(sql.isTransaction,false);
  assert.equal(await db.prepare("SELECT name FROM sqlite_master WHERE name='seen'").first(),null);
});

function trafficSchema(sql) {
  sql.exec(`CREATE TABLE counts(day TEXT,tool TEXT,experiment TEXT,variant TEXT,type TEXT,total INTEGER,
      PRIMARY KEY(day,tool,experiment,variant,type));
    CREATE TABLE count_minutes(minute INTEGER, tool TEXT, experiment TEXT, variant TEXT, type TEXT,
      total INTEGER, PRIMARY KEY(minute,tool,experiment,variant,type)) WITHOUT ROWID;
    CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT);
    CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client));
    CREATE TABLE reports(status TEXT);`);
  for (const unit of ['day','minute']) {
    for (const kind of ['screened','open']) {
      sql.exec(`CREATE TABLE ${kind}_${unit}s(${unit} ${unit === 'day' ? 'TEXT' : 'INTEGER'},
        tool TEXT, experiment TEXT, measured INTEGER, total INTEGER,
        ${kind === 'open' ? 'flagged INTEGER, reloads INTEGER,' : ''}
        PRIMARY KEY(${unit},tool,experiment)) WITHOUT ROWID`);
    }
  }
  sql.exec(read('counter-2026-12-26.sql').split('ALTER TABLE agent_days')[0]);
}

test('real visitor, action, bot filtering, Admin, scheduled review and public counter use one SQLite database', async t => {
  const {sql,db} = fixture(t);
  trafficSchema(sql);
  const origin = 'https://coolcode.ca', page = '8a5edab282632443';
  const env = {DB:db,TOOL_REACH_KEY:'test-only'};
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2027-01-01T00:00:00Z')});
  t.mock.method(globalThis, 'fetch', async url => {
    if (url === 'https://api.github.com/user') return Response.json({id:911357});
    if (url === origin + '/assets/site-page-ids.json') return Response.json([page]);
    return new Response(null,{status:503}); // no external crawler-list traffic
  });
  async function send(tool, type = 'pageview', extra = {}, headers = {}) {
    const req = new Request(origin + '/event', {method:'POST',
      headers:{Origin:origin,'User-Agent':'Mozilla/5.0 Chrome/127.0','CF-Connecting-IP':'192.0.2.1',...headers},
      body:JSON.stringify({tool,type,nav:'navigate',...(type==='pageview'?{actions:true}:{}),...extra})});
    req.cf = {country:'CA',asn:64500};
    const pending = [];
    const response = await worker.fetch(req,env,{waitUntil(task){pending.push(task);}});
    await Promise.all(pending);
    assert.equal(response.status,204);
  }
  await send('namewaves');
  await send('namewaves','tool-action');
  await send('site','pageview',{page});
  await send('namewaves','pageview',{automated:true});
  await send('namewaves','pageview',{nav:'reload'});
  await send('atip','pageview',{}, {DNT:'1'});
  t.mock.timers.tick(6*60000);
  for (let n=0; n < 8; n++) await send('atip','pageview',{}, {'CF-Connecting-IP':'192.0.2.'+(10+n)});
  t.mock.timers.tick(9*60000);
  await worker.scheduled({cron:'*/15 * * * *'},env);
  assert.equal(await db.prepare('SELECT sum(failures) AS failures FROM recording_health').first('failures'),0);
  const numbers = 'sum(total),sum(included),sum(opened),sum(refreshed)';
  for (const table of ['counts','count_minutes']) {
    assert.deepEqual(await db.prepare(`SELECT ${numbers} FROM ${table}`).raw(),[[12,11,10,1]]);
  }
  const admin = await worker.fetch(new Request(origin+'/admin/growth?days=1',
    {headers:{Authorization:'Bearer fixture-owner'}}),env);
  assert.equal(admin.status,200);
  const {rows:[row]} = await admin.json();
  assert.deepEqual([row.opens,row.held,row.kept,row.keptActions],[9,8,1,1]);
  const prior = globalThis.caches;
  globalThis.caches = {default:{async match(){},async put(){}}};
  t.after(() => {if (prior === undefined) delete globalThis.caches; else globalThis.caches = prior;});
  const result = await preview.fetch(new Request(origin+'/total'),{COUNTS:db},{waitUntil(){}});
  assert.equal(result.status,200);
  const {views,filtered,opens} = await result.json();
  assert.deepEqual([views,filtered.views,opens?.views],[12,11,2]);
});
