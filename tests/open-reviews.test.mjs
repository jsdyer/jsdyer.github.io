import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {createHmac,randomBytes} from 'node:crypto';

const source=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const worker=(await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))).default;

function setup(t){
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-31T23:59:59Z')});
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  db.exec(`CREATE TABLE counter_days(day TEXT PRIMARY KEY, checked INTEGER, sealed INTEGER, eligible INTEGER,
    toolShort INTEGER,toolDistributed INTEGER,siteShort INTEGER,siteDistributed INTEGER)`);
  const key=randomBytes(32).toString('hex'),endpoint='https://vps.example.org/coolcode-intake/v1';
  const writes=[],queries=[];
  const env={DB:{prepare(sql){writes.push(sql);throw Error('D1 must not be used')}},REPORTING_VPS:endpoint+'#'+key};
  t.mock.method(globalThis,'fetch',async (url,{body,headers})=>{
    assert.equal(url,endpoint);
    assert.equal(headers['X-CC-Signature'],createHmac('sha256',key).update(Date.now()+'\n'+body).digest('hex'));
    const {op,items}=JSON.parse(body);
    assert.equal(op,'batch');
    assert.equal(items.length,1);
    const [[sql,args]]=items;
    assert.match(sql,/^SELECT day,eligible,toolShort,toolDistributed,siteShort,siteDistributed\s+FROM counter_days WHERE sealed=1 AND day<=\? ORDER BY day DESC LIMIT 366$/);
    queries.push(args);
    return Response.json({results:[{success:true,results:db.prepare(sql).all(...args)}]});
  });
  t.after(()=>assert.deepEqual(writes,[]));
  return {env,db,queries,get:(suffix='',method='GET')=>worker.fetch(
    new Request('https://example.org/public/open-reviews'+suffix,{method}),env)};
}

test('signed SQLite read releases sealed days at least 24 hours after close, with small groups protected',async t=>{
  const {db,queries,get}=setup(t);
  db.exec(`INSERT INTO counter_days VALUES
    ('2026-12-31',999,1,900,0,0,0,0),
    ('2026-12-30',999,1,310,10,70,30,100),
    ('2026-12-29',999,1,310,5,70,30,100),
    ('2026-12-28',999,1,310,5,70,0,0),
    ('2026-12-27',999,1,310,0,305,0,0),
    ('2026-12-26',999,1,310,5,0,0,0),
    ('2026-12-25',999,1,9,0,0,0,0),
    ('2026-12-24',999,0,800,0,0,0,0),
    ('2026-12-23',999,1,100,0,0,0,0)`);
  const days=[{day:'2026-12-23',eligible:100,short:0,distributed:0,kept:100},
    {day:'2026-12-29',eligible:310,short:null,distributed:null,kept:105}];
  const early=await get();
  assert.equal(early.status,200);
  assert.deepEqual(await early.json(),{version:1,days});
  t.mock.timers.tick(1000);
  const later=await get();
  days.push({day:'2026-12-30',eligible:310,short:40,distributed:170,kept:100});
  assert.deepEqual(await later.json(),{version:1,days});
  assert.deepEqual(queries,[['2026-12-29'],['2026-12-30']]);
});

test('invalid source totals do not escape, and alternate routes cannot select public data',async t=>{
  const {env,db,queries,get}=setup(t);
  db.exec("INSERT INTO counter_days VALUES ('2026-12-29',999,1,10,20,0,0,0)");
  const failed=await get();
  assert.equal(failed.status,503);
  assert.doesNotMatch(await failed.text(),/counter_days|vps\.example|SELECT|999/);
  assert.equal((await get('?day=2026-12-29')).ok,false);
  assert.equal((await get('','POST')).ok,false);
  delete env.REPORTING_VPS;
  assert.equal((await get()).ok,false);
  assert.equal(queries.length,1);
});
