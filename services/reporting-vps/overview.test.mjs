import assert from 'node:assert/strict';
import {createHash,randomUUID} from 'node:crypto';
import {mkdtempSync,readFileSync,rmSync,statSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {DatabaseSync} from 'node:sqlite';
import test from 'node:test';
import {Store} from './store.mjs';
import {overview} from './overview.mjs';

function fixture(t){
  const dir=mkdtempSync(tmpdir()+'/private-overview-');
  const store=new Store(dir,'e'.repeat(64),true);
  t.after(()=>{store.close();rmSync(dir,{recursive:true,force:true});});
  const event={id:randomUUID(),limit:[1,'event','a'.repeat(32)],
    items:[['INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES(?,?,?,?,?,1)',
      ['2027-01-01','private-tool','','','pageview']]]};
  store.enqueue(event);
  store.enqueue(event);
  return store;
}

test('capture exposes queue and process metrics without payloads, paths, errors or keys',t=>{
  const store=fixture(t);
  store.error='private-message';
  store.reviewError=true;
  const start=Date.now(),data=overview(store);
  assert.equal(data.version,1);
  assert.ok(data.asOf>=start&&data.asOf<=Date.now());
  assert.equal(data.phase,'capture');
  assert.equal(data.raw,null);
  assert.equal(data.applied,0);
  assert.equal(data.pending,1);
  assert.equal(data.duplicates,1);
  assert.ok(data.lastDelivery>0);
  assert.equal(data.lastReview,0);
  assert.equal(data.workload,null);
  assert.equal(data.receiverError,true);
  assert.equal(data.reviewError,true);
  assert.deepEqual(data.databases.reports,{bytes:0,walBytes:0,tables:0});
  assert.equal(data.databases.inbox.tables,5);
  assert.ok(data.disk.total>0&&data.disk.free>=0&&data.disk.free<=data.disk.total);
  assert.ok(data.process.rss>0&&data.process.uptime>=0);
  assert.doesNotMatch(JSON.stringify(data),/private|fingerprint|payload|secret|[a-f0-9]{32}/);
});

test('live summary uses the running baseline and leaves the queue, files and counters untouched',async t=>{
  const store=fixture(t);
  const ready=store.dir+'/ready.sqlite',seed=new DatabaseSync(ready);
  seed.exec('CREATE TABLE counts(day,tool,experiment,variant,type,total); CREATE VIEW private_view AS SELECT * FROM counts');
  seed.close();
  const sha256=createHash('sha256').update(readFileSync(ready)).digest('hex');
  writeFileSync(ready+'.checked.json',JSON.stringify({version:1,tables:75,verified:true,sha256}));
  await store.pump();
  store.lastReview=Date.now();
  const sample={since:Date.now()};
  store.meter={snapshot:()=>sample};
  store.total=store.publish=()=>assert.fail('overview must not recount or publish');
  for(const db of [store.inbox,store.db])db.exec('PRAGMA query_only=ON');
  const data=overview(store);
  assert.equal(data.phase,'live');
  assert.equal(data.pending,0);
  assert.equal(data.applied,1);
  assert.equal(data.duplicates,1);
  assert.equal(data.raw,1);
  assert.equal(data.lastReview,store.lastReview);
  assert.equal(data.receiverError,false);
  assert.equal(data.reviewError,false);
  assert.deepEqual(data.workload,sample);
  assert.equal(data.databases.reports.tables,8);
  for(const name of ['inbox','reports']){
    const path=store.dir+'/'+name+'.sqlite';
    assert.equal(data.databases[name].bytes,statSync(path).size);
    assert.equal(data.databases[name].walBytes,statSync(path+'-wal').size);
  }
  assert.doesNotMatch(JSON.stringify(data),/private|fingerprint|payload|secret|[a-f0-9]{32}/);
});

test('host status keeps only approved numeric fields and service flags',t=>{
  const store=fixture(t);
  const file=store.dir+'/host-health.json';
  const data={at:Date.now(),uptime:20,load:0.5,ramTotal:100,ramFree:40,cores:4,backup:null,
    services:{apache:true,docker:true,watchdog:false,sources:null}};
  writeFileSync(file,JSON.stringify({...data,secret:'private',services:{...data.services,extra:'private'}}));
  assert.deepEqual(overview(store).host,data);
  for(const bad of ['not json',JSON.stringify({...data,uptime:'private'}),'x'.repeat(8192)]){
    writeFileSync(file,bad);
    assert.equal(overview(store).host,null);
  }
});
