import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash,randomUUID} from 'node:crypto';
import {DatabaseSync} from 'node:sqlite';
import {mkdtempSync,readFileSync,rmSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {Store} from './store.mjs';

const key='d'.repeat(64),client='a'.repeat(32);
function fixture(t){
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2027-01-01T23:59:59Z')});
  const dir=mkdtempSync(tmpdir()+'/limiter-');
  let store=new Store(dir,key,true);
  t.after(()=>{store.close();rmSync(dir,{recursive:true,force:true});});
  const ready=dir+'/ready.sqlite';
  const seed=new DatabaseSync(ready);
  seed.exec('CREATE TABLE counts(day,tool,experiment,variant,type,total)');
  seed.close();
  const sha256=createHash('sha256').update(readFileSync(ready)).digest('hex');
  writeFileSync(ready+'.checked.json',JSON.stringify({version:1,tables:75,verified:true,sha256}));
  return {store,reopen(){store.close();return store=new Store(dir,key);}};
}
function event(){
  return {id:randomUUID(),limit:[Math.floor(Date.now()/300000),'event',client],
    items:[['INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES(?,?,?,?,?,1)',
      ['2027-01-01','atip','','','pageview']]]};
}
const changes=store=>store.inbox.prepare('SELECT total_changes() AS n').get().n;
const entries=store=>store.inbox.prepare('SELECT * FROM throttled_minutes ORDER BY minute').all().map(r=>({...r}));

test('the 240-event cap counts anonymous attempts only, without new accepted or duplicate writes',async t=>{
  const {store}=fixture(t);
  const first=event(),before=changes(store);
  assert.equal(store.throttledToday(),0);
  for(let i=0;i<240;i++)assert.deepEqual(store.enqueue(i?event():first),{accepted:true,duplicate:false});
  assert.equal(changes(store)-before,240*3,'only limiter, inbox and state changed');
  assert.deepEqual(store.enqueue(first),{accepted:true,duplicate:true});
  assert.equal(changes(store)-before,240*3+1);
  assert.deepEqual(entries(store),[]);
  const rejected=event(),state=store.state();
  for(const row of [rejected,rejected,event()])assert.deepEqual(store.enqueue(row),{limited:true});
  assert.equal(changes(store)-before,240*3+1+3);
  assert.equal(store.inbox.prepare('SELECT hits FROM rate').get().hits,240);
  assert.equal(store.throttledToday(),3);
  assert.deepEqual(entries(store),[{minute:Math.floor(Date.now()/60000),attempts:3}]);
  assert.deepEqual(store.state(),state);
  assert.equal(store.pending(),240);
  assert.equal(store.inbox.prepare('SELECT 1 FROM inbox WHERE id=?').get(rejected.id),undefined);
  // A different client and a different kind still get independent quotas.
  const other=event(),kind=event();
  other.limit[2]='b'.repeat(32);
  kind.limit[1]='question';
  for(const item of [other,kind])assert.equal(store.enqueue(item).accepted,true);
  for(let i=0;i<5;i++)await store.pump();
  assert.equal(store.ready(),true);
  assert.equal(store.state().applied,242);
  assert.equal(store.total(),242);
  assert.equal(store.db.prepare('SELECT count(*) AS n FROM _cc_receipts').get().n,242);
  assert.equal(store.throttledToday(),3);
});

test('arrival minutes use the indexed UTC day and expire on an idle heartbeat after 90 days',t=>{
  const {store}=fixture(t),minute=Math.floor(Date.now()/60000);
  const row=event();
  store.inbox.prepare('INSERT INTO rate VALUES(?,?,?,240)').run(...row.limit);
  assert.deepEqual(store.enqueue(row),{limited:true});
  t.mock.timers.tick(1000);
  assert.equal(store.throttledToday(),0);
  for(let i=0;i<2;i++)assert.deepEqual(store.enqueue(row),{limited:true});
  assert.deepEqual(entries(store),[{minute,attempts:1},{minute:minute+1,attempts:2}]);
  const spy=t.mock.method(store.inbox,'prepare');
  assert.equal(store.throttledToday(),2);
  const query=spy.mock.calls[0].arguments[0];
  spy.mock.restore();
  const plan=store.inbox.prepare('EXPLAIN QUERY PLAN '+query).all(minute+1,minute+1441);
  assert.match(plan[0].detail,/SEARCH throttled_minutes USING INTEGER PRIMARY KEY/);
  t.mock.timers.tick((90*1440-1)*60000);
  store.publish();
  assert.deepEqual(entries(store),[{minute:minute+1,attempts:2}]);
  t.mock.timers.tick(60000);
  store.publish();
  assert.deepEqual(entries(store),[]);
});

test('legacy inbox upgrade, backup and restart preserve the queue, cap and separate history',async t=>{
  const {store:legacy,reopen}=fixture(t);
  const row=event();
  legacy.enqueue(row);
  legacy.inbox.exec('DROP TABLE throttled_minutes; UPDATE rate SET hits=240');
  const upgraded=reopen();
  assert.equal(upgraded.throttledToday(),0);
  assert.equal(upgraded.pending(),1);
  assert.deepEqual(upgraded.enqueue(event()),{limited:true});
  await upgraded.pump();
  const archived=new Store(upgraded.backup(),key);
  try{
    for(const store of [archived,reopen()]){
      assert.equal(store.throttledToday(),1);
      assert.equal(store.total(),1);
      assert.equal(store.pending(),0);
      assert.deepEqual(store.enqueue(row),{accepted:true,duplicate:true});
      assert.equal(store.throttledToday(),1);
    }
  }finally{archived.close();}
});

test('failed history writes never turn a denial into a retry, or hide an actual queue failure',t=>{
  const {store}=fixture(t),row=event();
  const warning=t.mock.method(console,'warn',()=>{});
  store.inbox.prepare('INSERT INTO rate VALUES(?,?,?,240)').run(...row.limit);
  store.inbox.exec(`CREATE TRIGGER no_history BEFORE INSERT ON throttled_minutes
    BEGIN SELECT RAISE(ROLLBACK,'failed metric'); END`);
  for(let i=0;i<2;i++)assert.deepEqual(store.enqueue(row),{limited:true});
  assert.equal(warning.mock.callCount(),1);
  assert.equal(store.inbox.isTransaction,false);
  assert.equal(store.pending(),0);
  assert.equal(store.throttledToday(),0);
  const other=event();
  other.limit[2]='b'.repeat(32);
  assert.deepEqual(store.enqueue(other),{accepted:true,duplicate:false});
  store.inbox.exec(`CREATE TRIGGER no_queue BEFORE INSERT ON inbox
    BEGIN SELECT RAISE(ROLLBACK,'failed queue'); END`);
  assert.throws(()=>store.enqueue({...other,id:randomUUID()}),/failed queue/);
  assert.equal(store.pending(),1);
});
