import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import worker from '../services/preview-counter/worker.mjs';

function fixture(t) {
  const db=new DatabaseSync(':memory:');
  db.exec(`CREATE TABLE counts(day TEXT, type TEXT, tool TEXT, total INTEGER);
    CREATE TABLE screened_days(day TEXT,tool TEXT,measured INTEGER,total INTEGER);
    CREATE TABLE counter_snapshot(id INTEGER PRIMARY KEY,first TEXT,last TEXT,checked INTEGER,
      eligible INTEGER,toolShort INTEGER,toolDistributed INTEGER,siteShort INTEGER,siteDistributed INTEGER,kept INTEGER);
    INSERT INTO counter_snapshot VALUES(1,'2026-12-03','2026-12-03',unixepoch('2026-12-03 10:00')/60,1,0,0,0,0,1);
    CREATE VIEW traffic_screened_days AS SELECT * FROM screened_days;
    INSERT INTO counts VALUES('2026-11-19','pageview','old',1700),
      ('2026-12-02','pageview','site',29),('2026-12-03','pageview','tool',1),
      ('2026-12-03','click','tool',700),('2026-12-04','impression','tool',50);
    INSERT INTO screened_days VALUES('2026-12-02','site',12,3),('2026-12-03','tool',1,1);`);
  const cache=new Map(), reads=[];
  const original=globalThis.caches;
  globalThis.caches={default:{match:async k=>cache.get(k.url)?.clone(),put:async(k,r)=>{cache.set(k.url,r);}}};
  t.after(()=>{db.close();if (original)globalThis.caches=original;else delete globalThis.caches;});
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-03T10:00Z')});
  const env={COUNTS:{prepare(sql) {
    if(sql.startsWith('SELECT first,last,kept AS views,checked FROM counter_snapshot'))return {
      first:async()=>{reads.push([sql]);return db.prepare(sql).get();}
    };
    assert.match(sql,/^SELECT MIN\(day\).*SUM\(total\).*FROM (counts WHERE type='pageview' AND|traffic_screened_days WHERE) day (<|>=) \?$/);
    return {bind:split=>({first:async()=>{
      reads.push([sql,split]);
      return {...db.prepare(sql).get(split),other:'must stay private'};
    }})};
  }}};
  const get=(path='/total',method='GET')=>worker.fetch(new Request('https://example.org'+path,{method}),env,{waitUntil(){}});
  const expire=()=>cache.delete('https://example.org/total-v6');
  return {db,env,cache,reads,get,expire};
}
const opens={checked:'2026-12-03T10:00:00.000Z',first:'2026-12-03',last:'2026-12-03',views:1};
const raw={opens,first:'2026-11-19',last:'2026-12-03',views:1730};
const filtered={first:'2026-12-02',last:'2026-12-03',views:4};

test('one fixed public read caches both date ranges and preserves the original pageview total',async t=>{
  const {get,reads,expire,cache,env}=fixture(t);
  for(const path of ['/','/total?day=1','/admin/stats','/total-v5'])assert.equal((await get(path)).status,404);
  assert.equal((await get('/total','POST')).status,404);
  assert.equal(reads.length,0);
  cache.set('https://example.org/total-v5',Response.json(raw));
  for(let i=0;i<2;i++){
    const r=await get();
    assert.equal(r.headers.get('cache-control'),'public, max-age=60');
    assert.equal(r.headers.get('access-control-allow-origin'),'https://coolcode.ca');
    assert.deepEqual(await r.json(),{...raw,filtered});
  }
  assert.equal(reads.length,5);
  expire();
  assert.deepEqual(await (await get()).json(),{...raw,filtered});
  assert.equal(reads.length,8);
  assert.ok(reads.slice(-3).filter(([,d])=>d).every(([sql,day])=>sql.endsWith('>= ?')&&day==='2026-12-03'));
  cache.clear();
  env.COUNTS=null;
  const r=await get();
  assert.equal(r.status,503);
  assert.equal(r.headers.get('cache-control'),'no-store');
});

test('a real zero, missing coverage, inconsistent counts and a failed screened read are distinct',async t=>{
  const {db,get,cache}=fixture(t);
  for(const [sql,expected] of [
    ['UPDATE screened_days SET total=0',{...filtered,views:0}],
    ['UPDATE screened_days SET total=8000',null],
    ['DELETE FROM screened_days',null],
    ['DROP TABLE screened_days',null]
  ]){
    db.exec(sql);
    cache.clear();
    assert.deepEqual(await (await get()).json(),{...raw,filtered:expected,opens:expected?.views===0 ? null : opens});
  }
});

test('raw totals settle at midnight and checked opens wait for the independent day close',async t=>{
  const {db,get,reads,expire}=fixture(t);
  t.mock.timers.setTime(Date.parse('2026-12-04T00:04Z'));
  assert.deepEqual(await (await get()).json(),{...raw,filtered});
  assert.ok(reads.filter(([,d])=>d).every(([,day])=>day==='2026-12-03'));
  db.exec("UPDATE counts SET total=total+2 WHERE day='2026-12-03' AND type='pageview'; UPDATE screened_days SET total=total+1,measured=measured+2 WHERE day='2026-12-03'");
  t.mock.timers.setTime(Date.parse('2026-12-04T00:05Z'));
  expire();
  assert.deepEqual(await (await get()).json(),{...raw,views:1732,filtered:{...filtered,views:5}});
  assert.ok(reads.slice(-5).filter(([,d])=>d).every(([,day])=>day==='2026-12-04'));
});

test('a missing or impossible opens series can never fall back to other counts',async t=>{
  const {db,get,cache}=fixture(t);
  for (const sql of ['UPDATE counter_snapshot SET kept=2','UPDATE counter_snapshot SET kept=1, checked=checked+60',
    'UPDATE counter_snapshot SET checked=checked-60,eligible=5,kept=5',
    'DELETE FROM counter_snapshot','DROP TABLE counter_snapshot']){
    db.exec(sql);
    cache.clear();
    assert.deepEqual(await (await get()).json(),{...raw,filtered,opens:null});
  }
});

test('only the checked value is published and corrections bypass prior-day caches',async t=>{
  const {db,get,cache,expire}=fixture(t);
  db.exec('UPDATE counter_snapshot SET siteDistributed=1,kept=0');
  cache.set('https://example.org/total-v5',Response.json(raw));
  assert.deepEqual(await (await get()).json(),{...raw,filtered,opens:{...opens,views:0}});
  // The public Worker never subtracts from the private numbers a second time.
  db.exec('UPDATE counter_snapshot SET siteDistributed=0,kept=1');
  expire();
  assert.deepEqual(await (await get()).json(),{...raw,filtered});
});
