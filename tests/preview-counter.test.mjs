import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import worker from '../services/preview-counter/worker.mjs';

import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const writer=readFileSync(new URL('../services/cloudflare-visitor/public-counter.js',import.meta.url),'utf8');
const {schema,rollup,params,refresh}=runInNewContext(writer+'\n({schema:pageTotalsSchema,rollup:pageTotalsRollup,params:pageTotalsParams,refresh:refreshPageTotals})');

function fixture(t) {
  const db=new DatabaseSync(':memory:');
  db.exec(`CREATE TABLE counts(day TEXT, type TEXT, tool TEXT, total INTEGER, screened INTEGER DEFAULT 0,included INTEGER DEFAULT 0); CREATE INDEX by_day ON counts(day);
    CREATE TABLE screened_days(day TEXT,tool TEXT,measured INTEGER,total INTEGER);
    CREATE TABLE counter_snapshot(id INTEGER PRIMARY KEY,first TEXT,last TEXT,checked INTEGER,
      eligible INTEGER,toolShort INTEGER,toolDistributed INTEGER,siteShort INTEGER,siteDistributed INTEGER,kept INTEGER);
    INSERT INTO counter_snapshot VALUES(1,'2026-12-03','2026-12-03',unixepoch('2026-12-03 10:00')/60,1,0,0,0,0,1);
    CREATE VIEW traffic_screened_days AS SELECT * FROM screened_days;
    INSERT INTO counts(day,type,tool,total) VALUES('2026-11-19','pageview','old',1700),
      ('2026-12-02','pageview','site',29),('2026-12-03','pageview','tool',1),
      ('2026-12-03','click','tool',700),('2026-12-04','impression','tool',50);
    INSERT INTO screened_days VALUES('2026-12-02','site',12,3),('2026-12-03','tool',1,1);`);
  const cache=new Map(), reads=[];
  const original=globalThis.caches;
  globalThis.caches={default:{match:async k=>cache.get(k.url)?.clone(),put:async(k,r)=>{cache.set(k.url,r);}}};
  t.after(()=>{db.close();if (original)globalThis.caches=original;else delete globalThis.caches;});
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-03T10:00Z')});
  db.exec(schema);
  const env={COUNTS:{prepare(sql) {
    if(sql===schema)return {run:()=>db.exec(schema)};
    if(sql===rollup)return {bind:(...args)=>({run:()=>db.prepare(sql).run(...args)})};
    assert.match(sql,/FROM public_page_totals p LEFT JOIN counter_snapshot/);
    assert.doesNotMatch(sql,/SUM|FROM counts|FROM traffic_/i);
    return {first:async()=>{reads.push(sql);return {...db.prepare(sql).get(),private:'hidden'};}};
  }}};
  const tick=()=>refresh(env.COUNTS,new Date());
  db.prepare(rollup).run(...params(new Date()));
  const get=(path='/total',method='GET')=>worker.fetch(new Request('https://example.org'+path,{method}),env,{waitUntil(){}});
  const expire=()=>cache.delete('https://example.org/total-v7');
  return {db,env,cache,reads,get,expire,tick};
}
const opens={checked:'2026-12-03T10:00:00.000Z',first:'2026-12-03',last:'2026-12-03',views:1};
const raw={opens,first:'2026-11-19',last:'2026-12-03',views:1730};
const filtered={first:'2026-12-02',last:'2026-12-03',views:4};

test('one fixed public read caches a snapshot and preserves the original pageview total',async t=>{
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
  assert.equal(reads.length,1);
  expire();
  assert.deepEqual(await (await get()).json(),{...raw,filtered});
  assert.equal(reads.length,2);
  cache.clear();
  env.COUNTS=null;
  const r=await get();
  assert.equal(r.status,503);
  assert.equal(r.headers.get('cache-control'),'no-store');
});

test('a real zero, missing coverage, inconsistent counts and a failed screened read are distinct',async t=>{
  const {db,get,cache}=fixture(t);
  for(const [sql,expected] of [
    ['UPDATE public_page_totals SET fViews=0',{...filtered,views:0}],
    ['UPDATE public_page_totals SET fViews=8000',null],
    ['UPDATE public_page_totals SET fFirst=NULL',null],
    ['UPDATE public_page_totals SET fLast=NULL,fViews=NULL',null]
  ]){
    db.exec(sql);
    cache.clear();
    assert.deepEqual(await (await get()).json(),{...raw,filtered:expected,opens:expected?.views===0 ? null : opens});
  }
});

test('raw totals settle at midnight and checked opens wait for the independent day close',async t=>{
  const {db,get,reads,expire,tick}=fixture(t);
  t.mock.timers.setTime(Date.parse('2026-12-04T00:04Z'));
  assert.deepEqual(await (await get()).json(),{...raw,filtered});
  await tick();
  assert.equal(db.prepare('SELECT split FROM public_page_totals').get().split,'2026-12-03');
  db.exec("UPDATE counts SET total=total+2 WHERE day='2026-12-03' AND type='pageview'; UPDATE screened_days SET total=total+1,measured=measured+2 WHERE day='2026-12-03'");
  t.mock.timers.setTime(Date.parse('2026-12-04T00:05Z'));
  await tick();
  expire();
  assert.deepEqual(await (await get()).json(),{...raw,views:1732,filtered:{...filtered,views:5}});
  assert.equal(db.prepare('SELECT split FROM public_page_totals').get().split,'2026-12-04');
});

test('a missing or impossible opens series can never fall back to other counts',async t=>{
  const {db,get,cache}=fixture(t);
  for (const sql of ['UPDATE counter_snapshot SET kept=2','UPDATE counter_snapshot SET kept=1, checked=checked+60',
    'UPDATE counter_snapshot SET checked=checked-60,eligible=5,kept=5',
    'DELETE FROM counter_snapshot']){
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

test('compact rows, missed days, duplicate and out-of-order ticks use a bounded range',async t=>{
  const {db,tick,get,expire}=fixture(t);
  const plan=db.prepare('EXPLAIN QUERY PLAN '+rollup).all(...params(new Date()));
  assert.ok(plan.some(p=>p.detail.includes('SEARCH counts USING INDEX by_day')));
  db.exec(`INSERT INTO counts VALUES ('2026-12-03','pageview','new',9,9,5),
    ('2026-12-05','pageview','site',11,11,7),('2026-12-06','pageview','site',1,1,1)`);
  t.mock.timers.setTime(Date.parse('2026-12-06T00:07Z'));
  await tick();
  await tick();
  assert.deepEqual(await (await get()).json(),{...raw,last:'2026-12-06',views:1751,
    filtered:{...filtered,last:'2026-12-06',views:17}});
  t.mock.timers.setTime(Date.parse('2026-12-05T21:00Z'));
  await tick();
  assert.equal(db.prepare('SELECT split FROM public_page_totals').get().split,'2026-12-06');
  t.mock.timers.setTime(Date.parse('2026-12-06T01:07Z'));
  db.exec("UPDATE counts SET included=included+2,total=total+2 WHERE day='2026-12-06'");
  await tick();expire();
  const current=await (await get()).json();
  assert.equal(current.views,1753);assert.equal(current.filtered.views,19);
  db.exec('DROP TABLE counts');
  await assert.rejects(tick);
  expire();
  assert.deepEqual(await (await get()).json(),current);
  db.exec('DELETE FROM public_page_totals');
  expire();
  assert.equal((await get()).status,503);
});
