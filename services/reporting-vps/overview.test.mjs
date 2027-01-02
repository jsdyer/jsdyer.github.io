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
  assert.equal(Object.hasOwn(data.databases,'operations'),false);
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

test('private RobotWatch separates Worker samples, receiver legs, empty minutes and blind spots',async t=>{
  const {intakeSummary}=await import('./overview.mjs');
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  const end=100*60000;
  const sample=()=>intakeSummary(db,end+55000);
  assert.deepEqual(sample(),{end,visitor:null,local:null});
  db.exec(`CREATE TABLE _cc_intake_coverage(minute,mask,peak,peakSecond);
    CREATE TABLE _cc_intake_minutes(minute,route,method,status,calls,sgSource);
    CREATE TABLE worker_route_minutes(minute,route,method,status,calls,sgSource,singapore);
    CREATE TABLE worker_legacy_minutes(minute,kind,calls);
    CREATE TABLE worker_host_minutes(minute,host,route,method,status,calls,sgSource);
    INSERT INTO worker_host_minutes VALUES(40,'original','/event','OPTIONS',204,8,5),
      (41,'original','/event','POST',204,10,2),(42,'original','/poll','GET',200,3,1),
      (42,'api','/event-backup','POST',202,2,2),(100,'api','/event','POST',204,100,0),
      (42,'private-query','/event','POST',204,100,0);
    INSERT INTO _cc_intake_coverage VALUES(40,63,0,NULL),(42,15,4,2520),(43,63,4,2580),(100,63,18,6001);
    INSERT INTO _cc_intake_minutes VALUES
      (39,'/event','POST',204,700,1),(42,'/event','POST',204,6,3),(43,'/total','GET',200,5,3),
      (43,'/event','OPTIONS',204,2,1),(43,'/poll','GET',503,2,0),(44,'/private-query','GET',0,1,0),
      (44,'/coolcode-intake/v1','POST',200,110,0),(45,'/coolcode-intake/v1','GET',200,3,0),
      (45,'@poll-refresh','GET',0,1,0),(100,'/event','POST',204,400,1);
    INSERT INTO worker_route_minutes VALUES
      (40,'/event','OPTIONS',204,8,5,6),(41,'/event','POST',204,10,2,4),
      (41,'/event-backup','POST',202,2,2,2),(41,'/event-backup','OPTIONS',204,1,0,1),
      (42,'/poll','GET',403,3,1,1),(100,'/event','POST',204,100,0,0);
    INSERT INTO worker_legacy_minutes VALUES(39,'pageview',90),(40,'pageview',6),(41,'suggestion',4);
    PRAGMA query_only=ON`);
  const data=sample(),{local,visitor}=data;
  assert.equal(data.end,end);
  assert.deepEqual(local.minutes.slice(0,6),[0,null,6,9,1,null]);
  assert.equal(local.calls,16);
  assert.equal(local.sg,7);
  assert.equal(local.peakAt,2520000);
  assert.equal(local.bridge,110);
  assert.equal(local.health,3);
  assert.equal(local.refresh,1);
  assert.equal(local.refreshErrors,1);
  assert.equal(local.errors,2);
  assert.equal(local.closed,1);
  assert.equal(visitor.calls,24);
  assert.equal(visitor.legacy,18);
  assert.deepEqual(visitor.hosts.original,{calls:21,sg:8,posts:10,checks:8,backups:0,
    first:2400000,last:2520000,lastEvent:2460000});
  assert.equal(visitor.hosts.api.backups,2);
  assert.equal(visitor.hosts.api.lastEvent,null);
  assert.equal(visitor.fallbackPosts,2);
  assert.equal(visitor.fallbackChecks,1);
  assert.equal(visitor.sg,7);
  assert.equal(visitor.sin,10);
  assert.deepEqual(visitor.types,{views:6,suggestions:4});
  assert.deepEqual(visitor.minutes.slice(0,4),[8,13,3,null]);
  assert.doesNotMatch(JSON.stringify(data),/private-query|coolcode-intake|@poll/);
});

test('operations file reports current WAL and table count without disclosing the import marker or schema',t=>{
  const store=fixture(t),path=store.dir+'/operations.sqlite';
  const db=new DatabaseSync(path);
  db.exec('CREATE TABLE private_names(id INTEGER PRIMARY KEY AUTOINCREMENT)');
  db.close();
  store.operationsDb=()=>assert.fail('overview must not activate a file');
  assert.equal(overview(store).databases.operations,null);
  writeFileSync(path+'.checked.json',JSON.stringify({version:1,verified:true,source:'b'.repeat(64),tables:1}));
  const before=overview(store);
  assert.deepEqual(before.databases.operations,{bytes:statSync(path).size,walBytes:0,tables:1,atImport:true});
  assert.equal(store.operations,undefined);
  store.operations=new DatabaseSync(path);
  store.operations.exec('PRAGMA journal_mode=WAL; CREATE TABLE private_labels(n); CREATE VIEW private_view AS SELECT n FROM private_labels; PRAGMA query_only=ON');
  const data=overview(store);
  assert.deepEqual(data.databases.operations,{bytes:statSync(path).size,walBytes:statSync(path+'-wal').size,tables:2});
  assert.ok(data.databases.operations.walBytes>0);
  assert.equal(data.workload,null);
  assert.doesNotMatch(JSON.stringify(data),/private|[a-f0-9]{64}/);
});

test('damaged operations metadata leaves delivery counts visible and never creates a missing file',t=>{
  const store=fixture(t),path=store.dir+'/operations.sqlite';
  writeFileSync(path+'.checked.json','PRIVATE');
  assert.equal(overview(store).databases.operations,null);
  assert.equal(statSync(path,{throwIfNoEntry:false}),undefined);
  writeFileSync(path,'');
  const data=overview(store);
  assert.equal(data.databases.operations,null);
  assert.equal(data.pending,1);
  assert.doesNotMatch(JSON.stringify(data),/PRIVATE/);
});
