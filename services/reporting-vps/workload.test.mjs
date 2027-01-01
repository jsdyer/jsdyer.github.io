import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash,randomUUID} from 'node:crypto';
import {DatabaseSync} from 'node:sqlite';
import {tmpdir} from 'node:os';
import {mkdirSync,mkdtempSync,readFileSync,rmSync,statSync,writeFileSync} from 'node:fs';
import {d1,workload} from './sqlite.mjs';
import {Store} from './store.mjs';
import {workloadHistory} from './overview.mjs';

const date='2027-01-01';
const empty={statements:0,rowsReturned:0,rowsChanged:0,errors:0};
function fixture(t){
  t.mock.timers.enable({apis:['Date'],now:Date.parse(date+'T23:59:50Z')});
  const dir=mkdtempSync(tmpdir()+'/workload-');
  const store={dir,inbox:new DatabaseSync(':memory:'),db:new DatabaseSync(':memory:')};
  const path=dir+'/workload.json';
  let meter;
  function start(){
    meter?.close();
    return meter=workload(store);
  }
  t.after(()=>{
    meter?.close();
    store.inbox.close();
    store.db.close();
    rmSync(dir,{recursive:true,force:true});
  });
  return {store,path,start,days(){meter.flush();return JSON.parse(readFileSync(path)).days;}};
}

test('live SQL activity records actual result rows, never stale change counts or sensitive values',async t=>{
  const {store,path,start,days}=fixture(t);
  const prepare=DatabaseSync.prototype.prepare;
  store.db.exec('CREATE TABLE events(id INTEGER PRIMARY KEY,code TEXT);INSERT INTO events VALUES(1,NULL)');
  const meter=start(),api=d1(store.db);
  const insert=api.prepare('INSERT OR IGNORE INTO events(id,code) VALUES(?,?) RETURNING id');
  const returned=await api.batch([
    insert.bind(2,'private-detail'),insert.bind(2,'ignored'),
    api.prepare('CREATE TABLE IF NOT EXISTS events(id INTEGER)'),
    api.prepare('SELECT COUNT(*) AS n FROM events')
  ]);
  assert.deepEqual(returned.map(x=>x.results),[[{id:2}],[],[],[{n:2}]]);
  assert.equal(await api.prepare('SELECT id FROM events ORDER BY id').first('id'),1);
  assert.equal(await api.prepare('SELECT id FROM events WHERE 0').first(),null);
  assert.deepEqual(await api.prepare('SELECT id FROM events ORDER BY id').raw({columnNames:true}),[['id'],[1],[2]]);
  assert.equal(store.db.prepare('SELECT 1').get()['1'],1);
  store.inbox.exec('CREATE TABLE cache(id INTEGER PRIMARY KEY)');
  const put=store.inbox.prepare('INSERT INTO cache VALUES(?)');
  put.run(123);
  put.run(456);
  store.inbox.exec('DELETE FROM cache');
  assert.throws(()=>store.db.prepare('SELECT * FROM sensitive_missing_table'));
  assert.throws(()=>store.db.prepare('INSERT INTO events(id) VALUES(2)').run(),/UNIQUE/);
  const actual=days()[date];
  assert.deepEqual(actual.reports,{statements:8,rowsReturned:6,rowsChanged:1,errors:2});
  assert.deepEqual(actual.inbox,{statements:2,rowsReturned:0,rowsChanged:4,errors:0});
  assert.deepEqual(days()[date],actual,'the counters do not count themselves');
  assert.equal(statSync(path).mode&0o777,0o600);
  assert.doesNotMatch(readFileSync(path,'utf8'),/sensitive|events|private-detail|ignored|INSERT|UNIQUE/);
  assert.equal(DatabaseSync.prototype.prepare,prepare);
  meter.flush();
  assert.deepEqual(days()[date],actual);
});

test('workload counts trigger effects and rolled-back work without changing transaction outcomes',async t=>{
  const {store,start,days}=fixture(t);
  start();
  const api=d1(store.db);
  store.db.exec(`CREATE TABLE events(id INTEGER PRIMARY KEY);
    CREATE TABLE audit(id INTEGER);
    CREATE TRIGGER stamp AFTER INSERT ON events BEGIN INSERT INTO audit VALUES(new.id); END;`);
  const put=api.prepare('INSERT INTO events VALUES(?)');
  await assert.rejects(api.batch([put.bind(1),put.bind(1)]),/UNIQUE/);
  assert.equal(store.db.isTransaction,false);
  assert.equal(store.db.prepare('SELECT * FROM audit').get(),undefined);
  assert.deepEqual(days()[date].reports,{statements:2,rowsReturned:0,rowsChanged:2,errors:1});
});

test('fresh capture, UTC rollover, retention and process restart preserve independent daily counters',t=>{
  const {store,start,days}=fixture(t);
  const db=store.db;
  store.db=null;
  const meter=start();
  store.inbox.prepare('SELECT 1').get();
  store.db=db;
  meter.attach();
  meter.attach();
  db.exec('CREATE TABLE events(id INTEGER)');
  const add=db.prepare('INSERT INTO events VALUES(1)');
  add.run();
  t.mock.timers.tick(10000);
  add.run();
  add.run();
  const old=days()[date];
  assert.deepEqual(old.inbox,{...empty,statements:1,rowsReturned:1});
  assert.deepEqual(old.reports,{...empty,statements:1,rowsChanged:1});
  start();
  db.prepare('INSERT INTO events VALUES(2)').run();
  assert.deepEqual(days()['2027-01-02'].reports,{...empty,statements:3,rowsChanged:3});
  assert.deepEqual(days()[date],old);
  t.mock.timers.tick(89*86400000);
  assert.deepEqual(Object.keys(days()),['2027-01-02','2027-04-01']);
});

test('failed counter publication and corrupt counters cannot block SQLite or overwrite an unreadable file',t=>{
  const {store,path,start,days}=fixture(t);
  const warning=t.mock.method(console,'warn',()=>{});
  const meter=start();
  mkdirSync(path+'.new');
  const sql=store.db.prepare('SELECT 123 AS n');
  assert.equal(sql.get().n,123);
  meter.flush();
  assert.equal(warning.mock.callCount(),1);
  rmSync(path+'.new',{recursive:true});
  assert.deepEqual(days()[date].reports,{...empty,statements:1,rowsReturned:1});
  meter.close();
  writeFileSync(path,'malformed');
  const next=workload(store);
  store.db.exec('CREATE TABLE accepted(n INTEGER)');
  assert.equal(store.db.prepare('INSERT INTO accepted VALUES(1)').run().changes,1);
  next.close();
  assert.equal(readFileSync(path,'utf8'),'malformed');
});

test('a live seed, replayed ID and read-only RobotWatch queries share the meter without double counting',async t=>{
  const dir=mkdtempSync(tmpdir()+'/workload-');
  const store=new Store(dir,'c'.repeat(64),true);
  store.meter=workload(store);
  t.after(()=>{store.meter.close();store.close();rmSync(dir,{recursive:true,force:true});});
  const ready=dir+'/ready.sqlite',seed=new DatabaseSync(ready);
  seed.exec('CREATE TABLE counts(day,tool,experiment,variant,type,total);CREATE TABLE count_minutes(minute)');
  seed.close();
  const sha256=createHash('sha256').update(readFileSync(ready)).digest('hex');
  writeFileSync(ready+'.checked.json',JSON.stringify({version:1,tables:75,verified:true,sha256}));
  const event={limit:[1,'event','1'.repeat(32)],id:randomUUID(),
    items:[['INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES(?,?,?,?,?,1)',
      [date,'atip','','','pageview']]]};
  assert.equal(store.enqueue(event).duplicate,false);
  await store.pump();
  assert.equal(store.enqueue(event).duplicate,true);
  await store.pump();
  await store.batch([['SELECT * FROM count_minutes',[]]],true);
  await assert.rejects(store.batch([['SELECT * FROM counts',[]]],true));
  assert.equal(store.total(),1);
  assert.equal(store.state().applied,1);
  store.meter.flush();
  const days=Object.values(JSON.parse(readFileSync(dir+'/workload.json')).days);
  // One seed baseline, one receipt, one pageview and one baseline increment.
  assert.equal(days.reduce((n,day)=>n+day.reports.rowsChanged,0),4);
  assert.equal(days.reduce((n,day)=>n+day.reports.errors,0),1);
  const before=workloadHistory(store,'all');
  store.db.prepare('SELECT 1').get();
  const snapshot=store.backup();
  const restored=new Store(snapshot,'c'.repeat(64));
  try{
    const saved=workloadHistory(restored,'all');
    assert.equal(saved.totals.reports.statements,before.totals.reports.statements+1);
    assert.equal(saved.totals.reports.rowsChanged,4);
    assert.equal(saved.totals.reports.errors,1);
    assert.equal(workloadHistory(restored,'1h').totals.reports.statements,saved.totals.reports.statements);
  }finally{restored.close();}
});

test('owner snapshots span quarter and UTC boundaries, omit gaps and survive partial-bin restarts',t=>{
  const {store,path,start}=fixture(t),since=Date.now(),quarter=900000;
  const first=since+10000-quarter,series=store.dir+'/workload-15m.json';
  const meter=start();
  const initialFiles=[path,series].map(p=>readFileSync(p,'utf8'));
  store.db.exec('CREATE TABLE events(id INTEGER PRIMARY KEY)');
  store.db.prepare('INSERT INTO events VALUES(1),(2) RETURNING id').all();
  store.inbox.prepare('SELECT 1').get();
  const before=meter.snapshot();
  const reports={...empty,statements:1,rowsReturned:2,rowsChanged:2};
  const inbox={...empty,statements:1,rowsReturned:1};
  assert.deepEqual(before,{since,updated:since,days:{[date]:{since,inbox,reports}},buckets:[{start:first,inbox,reports}]});
  before.buckets[0].reports.statements=100;
  before.days[date].inbox.injected='private';
  assert.deepEqual(meter.snapshot().buckets,[{start:first,inbox,reports}]);
  assert.deepEqual([path,series].map(p=>readFileSync(p,'utf8')),initialFiles,'dashboard read wrote files');
  t.mock.timers.tick(10000);
  store.db.exec('DELETE FROM events');
  assert.throws(()=>store.inbox.prepare('SELECT * FROM sensitive'));
  meter.close();
  assert.equal(statSync(series).mode&0o777,0o600);
  assert.deepEqual(Object.keys(JSON.parse(readFileSync(path))).sort(),['days','updated','version']);
  const resume=start();
  store.db.prepare('SELECT COUNT(*) FROM events').get();
  const second={start:first+quarter,inbox:{...empty,errors:1},reports:{...reports,rowsReturned:1}};
  assert.deepEqual(resume.snapshot().buckets,[{start:first,inbox,reports},second]);
  resume.close();
  t.mock.timers.tick(3*quarter);
  const later=start();
  store.inbox.prepare('SELECT 42').get();
  const snap=later.snapshot();
  assert.deepEqual(snap.buckets,[{start:first,inbox,reports},second,{start:first+4*quarter,inbox,reports:empty}]);
  assert.deepEqual(snap.days['2027-01-02'],{since:since+10000,inbox:{...inbox,errors:1},reports:second.reports});
  assert.doesNotMatch(JSON.stringify(snap)+readFileSync(series,'utf8'),/private|sensitive|SELECT|events/);
});

test('15-minute history keeps 192 bins while daily totals remain available',t=>{
  const {store,start}=fixture(t),meter=start();
  const query=store.inbox.prepare('SELECT 1');
  for(let i=0;i<195;i++){
    t.mock.timers.tick(900000);
    query.get();
  }
  const snap=meter.snapshot();
  assert.equal(snap.buckets.length,192);
  assert.equal(snap.buckets[0].start,Math.floor(Date.now()/900000)*900000-191*900000);
  assert.equal(snap.buckets.reduce((n,row)=>n+row.inbox.rowsReturned,0),192);
  assert.equal(Object.values(snap.days).reduce((n,row)=>n+row.inbox.rowsReturned,0),195);
  assert.deepEqual(start().snapshot(),snap);
});

test('an invalid dashboard sidecar cannot leak fields, disable daily counters or fabricate old intervals',t=>{
  const {store,start,days}=fixture(t),series=store.dir+'/workload-15m.json';
  const warning=t.mock.method(console,'warn',()=>{});
  const older=start();
  store.inbox.prepare('SELECT 1').get();
  older.close();
  t.mock.timers.tick(900000);
  const invalid=JSON.stringify({version:1,buckets:[[0,0,0,0,0,0,0,1,'private']]});
  writeFileSync(series,invalid);
  const meter=start();
  store.db.prepare('SELECT 42').get();
  const snap=meter.snapshot();
  assert.equal(warning.mock.callCount(),1);
  assert.equal(snap.buckets.length,1);
  assert.equal(snap.buckets[0].reports.rowsReturned,1);
  assert.equal(snap.days[date].inbox.rowsReturned,1);
  assert.doesNotMatch(JSON.stringify(snap),/private/);
  assert.deepEqual(days(),snap.days);
  assert.equal(readFileSync(series,'utf8'),invalid);
});


test('complete second history retains simultaneous peaks and exact gaps across a restart',t=>{
  const {store,start}=fixture(t),since=Date.now();
  const first=start();
  const job=store.db.prepare('SELECT 7');
  const queue=store.inbox.prepare('SELECT 3 UNION ALL SELECT 4');
  job.get();job.get();queue.all();
  first.flush();first.flush();
  let history=workloadHistory(store,'2027-01-01T23:59');
  assert.equal(history.step,1000);
  assert.equal(history.totals.seconds,1);
  assert.equal(history.totals.combined.rowsReturned,4);
  assert.equal(history.totals.combined.peak,3);
  assert.equal(history.totals.combined.peakAt,since);
  // Restart within the same second. New work accumulates without replay.
  const next=start();
  store.db.prepare('SELECT 1').get();
  t.mock.timers.tick(2000);
  for(let n=0;n<3;n++)store.inbox.prepare('SELECT 2').get();
  next.flush();
  for(const range of ['1h','24h','7d','30d','365d','all',date,date+'T23',date+'T23:59']){
    const result=workloadHistory(store,range);
    assert.deepEqual([result.version,result.since,result.exactSince,result.updated],[1,since,since,since+2000]);
    assert.ok(result.rows.length>0&&result.rows.length<=365);
    const {inbox,reports,combined,seconds,legacy}=result.totals;
    assert.deepEqual([inbox.statements,reports.statements,combined.statements],[4,3,7]);
    assert.deepEqual([inbox.peak,reports.peak,combined.peak],[3,3,4]);
    assert.deepEqual([inbox.peakAt,reports.peakAt,combined.peakAt],[since+2000,since,since]);
    assert.equal(combined.exactStatements,7);
    assert.equal(combined.rowsChanged,0);
    assert.equal(combined.rowsReturned,8);
    assert.equal(seconds,3);
    assert.equal(legacy,false);
  }
  history=workloadHistory(store,date+'T23:59');
  assert.deepEqual(history.rows.map(s=>s.combined.statements),[4,0,3]);
  next.close();
  t.mock.timers.tick(4000);
  const resumed=start();
  store.inbox.prepare('SELECT 8').get();
  resumed.flush();
  history=workloadHistory(store,date+'T23:59');
  assert.deepEqual(history.rows.map(s=>s.combined.statements),[4,0,3,1]);
  assert.equal(history.rows.at(-1).start,since+6000);
  assert.equal(history.totals.seconds,4);
  assert.equal(history.totals.combined.statements,8,'history reads and writes are unmetered');
});

test('coarse imports stay coarse, never overwrite exact seconds and outlive temporary files',t=>{
  const {store,start,path}=fixture(t),since=Date.now(),q=900000;
  const midnight=Date.parse(date+'T00:00Z'),prior=since+10000-q;
  const day={since:midnight,inbox:{...empty,statements:1000},reports:{...empty,statements:1234}};
  writeFileSync(path,JSON.stringify({version:1,days:{[date]:day}}));
  writeFileSync(store.dir+'/workload-15m.json',JSON.stringify({version:1,buckets:[[prior,50,2,4,1,25,8,6,0]]}));
  const first=start();
  store.db.prepare('SELECT 1').get();
  first.flush();
  const early=workloadHistory(store,'all');
  assert.equal(early.since,midnight);
  assert.equal(early.exactSince,since);
  assert.equal(early.totals.legacy,true);
  assert.equal(early.totals.combined.statements,2235);
  assert.equal(early.totals.combined.exactStatements,1);
  assert.equal(early.totals.combined.peak,1);
  const quarters=workloadHistory(store,date);
  assert.equal(quarters.totals.combined.statements,76);
  assert.equal(quarters.totals.legacy,true);
  assert.equal(workloadHistory(store,date+'T23').totals.combined.statements,1);
  assert.equal(workloadHistory(store,date+'T23:55').rows.length,0);
  first.close();
  t.mock.timers.tick(440*86400000);
  const next=start();
  store.inbox.prepare('SELECT 8').get();
  next.flush();
  assert.equal(workloadHistory(store,'365d').totals.combined.statements,1);
  const all=workloadHistory(store,'all');
  assert.ok(all.rows.length<=365);
  assert.equal(all.totals.combined.statements,2236);
  assert.equal(all.totals.combined.exactStatements,2);
  assert.equal(workloadHistory(store,date+'T23:59').totals.combined.statements,1);
  assert.equal(workloadHistory(store,date).totals.combined.statements,76);
});

test('UTC history validates ranges and older records never invent a timed peak',t=>{
  const {store,path,start}=fixture(t);
  for(const range of ['all-time','2027-02-29','2027-01-01T24','2027-01-01T00:60','0',null,{},'__proto__'])
    assert.throws(()=>workloadHistory(store,range),{status:400});
  assert.throws(()=>workloadHistory(store,'24h'),{status:503});
  writeFileSync(path,JSON.stringify({version:1,days:{'2026-12-31':{since:Date.parse('2026-12-31T05:06:00Z'),
    inbox:{...empty,statements:1200,secret:'private'},reports:empty}}}));
  const meter=start();
  t.mock.timers.tick(11000);
  store.db.prepare('SELECT 1').get();
  meter.flush();
  const history=workloadHistory(store,'7d');
  assert.equal(history.rows.at(-1).combined.statements,1);
  const daily=workloadHistory(store,'30d');
  assert.equal(daily.rows[0].combined.statements,1200);
  assert.equal(daily.rows[0].combined.peak,null);
  assert.equal(daily.rows[0].combined.peakAt,null);
  assert.equal(daily.rows[0].seconds,0);
  assert.doesNotMatch(JSON.stringify(daily),/secret|private/);
  assert.equal(daily.totals.combined.statements,1201);
  assert.equal(daily.totals.combined.peak,1);
  assert.equal(daily.totals.combined.peakAt,Date.parse('2027-01-02T00:00:01Z'));
});

test('failed archive transaction is isolated and can be retried without counting itself',t=>{
  const {store,start}=fixture(t);
  t.mock.method(console,'warn',()=>{});
  const meter=start();
  const q=store.inbox.prepare('SELECT 1');
  store.inbox.exec(`CREATE TRIGGER reject_archive BEFORE INSERT ON _cc_workload_rollups
    BEGIN SELECT RAISE(ABORT,'test failure'); END`);
  q.get();
  meter.flush();
  assert.equal(store.inbox.isTransaction,false);
  assert.equal(workloadHistory(store,'1h').totals.combined.statements,0);
  q.get();
  store.inbox.exec('DROP TRIGGER reject_archive');
  meter.flush();
  const report=workloadHistory(store,'all');
  assert.equal(report.totals.combined.statements,2);
  assert.equal(report.totals.combined.rowsChanged,0);
  assert.equal(workloadHistory(store,'1h').totals.combined.statements,2);
  store.inbox.exec('BEGIN');
  q.get();meter.flush();
  assert.equal(store.inbox.isTransaction,true);
  store.inbox.exec('ROLLBACK');
  meter.flush();
  assert.equal(workloadHistory(store,'1h').totals.combined.statements,3);
});

test('coarse files that cannot be read leave exact SQLite history available',t=>{
  const {store,path,start}=fixture(t);
  t.mock.method(console,'warn',()=>{});
  writeFileSync(path,'bad daily file');
  writeFileSync(store.dir+'/workload-15m.json','bad quarter file');
  const meter=start();
  store.db.prepare('SELECT ?').get('private report');
  meter.flush();
  assert.equal(readFileSync(path,'utf8'),'bad daily file');
  assert.equal(readFileSync(store.dir+'/workload-15m.json','utf8'),'bad quarter file');
  const history=workloadHistory(store,'1h');
  assert.equal(history.totals.reports.statements,1);
  assert.equal(history.totals.legacy,false);
  assert.doesNotMatch(JSON.stringify(history),/private|SELECT/);
  // A damaged archive record must not expose its contents or affect intake.
  store.inbox.exec("UPDATE _cc_workload_minutes SET payload=x'00'");
  assert.throws(()=>workloadHistory(store,'1h'),{status:503});
  assert.equal(store.db.prepare('SELECT 42 AS n').get().n,42);
  assert.equal(workloadHistory(store,'all').totals.reports.statements,1);
});
