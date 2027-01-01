import test from 'node:test';
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {DatabaseSync} from 'node:sqlite';
import {intakeTraffic} from './traffic.mjs';
import {publicRoutes,pollReader} from './public.mjs';
import {serve} from './server.mjs';
import {Store} from './store.mjs';

const headers={'x-cc-peer':'173.245.48.1','cf-ipcountry':'SG',origin:'https://coolcode.ca'};
const read=db=>db.prepare('SELECT * FROM _cc_intake_minutes ORDER BY route,method,status').all().map(r=>({...r}));
function simulate(meter,url='/event',method='POST',status=204,h=headers){
  const res=Object.assign(new EventEmitter(),{statusCode:status,writableFinished:status!==0});
  meter.observe({url,method,headers:h},res);
  res.emit('close');
  res.emit('close');
}
function setup(t,start=0){
  let ms=start;
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  const meter=intakeTraffic(()=>ms);
  const advance=(time,force=false)=>{ms=time;meter.flush(db,force);};
  const health=minute=>({...db.prepare('SELECT * FROM _cc_intake_coverage WHERE minute=?').get(minute)});
  return {db,meter,advance,health};
}
test('only finalized, fixed route counts are batched. Opt-outs, credentials and arbitrary path text are absent',async t=>{
  const {db,meter,advance,health}=setup(t);
  advance(0);
  for(let i=0;i<300;i++)simulate(meter);
  simulate(meter,'/event','OPTIONS',204,{'cf-ipcountry':'SG','x-cc-peer':'192.0.2.1'});
  simulate(meter,'/event','POST',204,{...headers,dnt:'1'});
  simulate(meter,'/event','POST',204,{...headers,'sec-gpc':'1'});
  simulate(meter,'/poll?token=never-log','SECRET',404);
  simulate(meter,'/coolcode-intake/v1','POST',403);
  simulate(meter,'/coolcode-intake/v1','GET',200);
  simulate(meter,'/poll','GET',0);
  meter.refresh(200);
  advance(1000);
  assert.deepEqual(read(db),[]);
  advance(1000,true);
  simulate(meter);
  advance(1000,true);
  assert.deepEqual(read(db).map(Object.values),[
    [0,'/coolcode-intake/v1','GET',200,1,0],
    [0,'/coolcode-intake/v1','POST',403,1,0],
    [0,'/event','OPTIONS',204,1,0],
    [0,'/event','POST',204,301,301],
    [0,'/other','OTHER',404,1,0],
    [0,'/poll','GET',0,1,1],
    [0,'@poll-refresh','GET',200,1,0]
  ]);
  assert.deepEqual(health(0),{minute:0,mask:0,peak:303,peakSecond:0});
  const store={db,ready:()=>true};
  for(const table of ['_cc_intake_minutes','_cc_intake_coverage']){
    for(const robot of [true,false]){
      await assert.rejects(Store.prototype.batch.call(store,[[`SELECT * FROM ${table}`,[]]],robot));
    }
  }
});

test('quiet intervals need all six slots. Partial starts and missed heartbeats stay partial',t=>{
  const {db,meter,advance,health}=setup(t,2000);
  for(let ms=4000;ms<=120000;ms+=2000)advance(ms);
  assert.equal(health(0).mask,62);
  assert.deepEqual(health(1),{minute:1,mask:63,peak:0,peakSecond:null});
  for(let ms=146000;ms<=180000;ms+=2000)advance(ms);
  assert.equal(health(2).mask,56);
  advance(182000);
  for(let i=0;i<5;i++)simulate(meter);
  advance(182010,true);
  for(let i=0;i<2;i++)simulate(meter);
  advance(182020,true);
  assert.equal(health(3).peak,7);
  const next=intakeTraffic(()=>185000);
  simulate(next);
  next.flush(db,true);
  assert.equal(health(3).peak,7);
  assert.equal(health(3).peakSecond,182);
  assert.equal(read(db)[0].calls,8);
});

test('failed flush rolls back all rows and retries once. Extended loss has a bounded buffer',t=>{
  const {db,meter,advance,health}=setup(t);
  advance(0);
  db.exec("CREATE TRIGGER fail BEFORE INSERT ON _cc_intake_coverage BEGIN SELECT RAISE(ROLLBACK,'unavailable'); END");
  simulate(meter);
  advance(1000,true);
  assert.deepEqual(read(db),[]);
  assert.equal(db.isTransaction,false);
  db.exec('DROP TRIGGER fail');
  db.exec('BEGIN IMMEDIATE');
  advance(2000,true);
  assert.equal(db.isTransaction,true);
  db.exec('ROLLBACK');
  advance(3000,true);advance(3000,true);
  assert.equal(read(db)[0].calls,1);
  assert.equal(health(0).peak,1);
  db.exec("CREATE TRIGGER fail BEFORE INSERT ON _cc_intake_minutes BEGIN SELECT RAISE(ABORT,'unavailable'); END");
  for(let i=1;i<=15;i++){
    advance(i*60000,true);simulate(meter);advance(i*60000+500,true);
  }
  db.exec('DROP TRIGGER fail');
  advance(901000,true);
  assert.deepEqual(read(db).map(x=>x.minute),[0,11,12,13,14,15]);
  assert.deepEqual(health(10),{});
});

test('shared poll refreshes count upstream HTTP status independently of validation and absent responses',async t=>{
  const {db,meter,advance}=setup(t);
  let time=0;
  const readPoll=pollReader(()=>{
    if(!time)return Response.json({private:'discard'});
    throw Error('offline');
  },()=>time,meter.refresh);
  await Promise.all(Array.from({length:100},readPoll));
  time=300000;
  await readPoll();
  advance(0,true);
  assert.deepEqual(read(db).map(Object.values),[
    [0,'@poll-refresh','GET',0,1,0],
    [0,'@poll-refresh','GET',200,1,0]
  ]);
});

test('real response completion records denied, public, bridge and shared poll activity; shutdown persists the last batch',async t=>{
  const original=globalThis.fetch;
  t.mock.method(globalThis,'fetch',()=>Response.json({active:null,settings:{announcement:'',links:[]},v2:{opening:'test',shortcuts:[],tools:[]}}));
  const db=new DatabaseSync(':memory:');
  const stop=Promise.withResolvers();
  const store={db,ready:()=>false,pump:async()=>{},dir:'/unused',close:stop.resolve};
  const server=serve(store,{},publicRoutes(store));
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  t.after(()=>{server.close();db.close();});
  const url='http://127.0.0.1:'+server.address().port;
  for(const [route,method,expect,h=headers] of [
    ['/poll','GET',200],['/poll','GET',200],['/poll','GET',403,{...headers,'x-cc-peer':'192.0.2.1'}],
    ['/total','GET',503],['/event','OPTIONS',204],['/coolcode-intake/v1','GET',200],
    ['/coolcode-intake/v1','POST',403],['/other?private=yes','GET',404]
  ]){
    const result=await original(url+route,{method,headers:h});
    assert.equal(result.status,expect);
    await result.arrayBuffer();
  }
  server.shutdown();
  await stop.promise;
  const rows=read(db);
  assert.equal(rows.reduce((n,r)=>n+r.calls,0),9);
  assert.equal(rows.filter(r=>r.route==='@poll-refresh').reduce((n,r)=>n+r.calls,0),1);
  assert.equal(rows.reduce((n,r)=>n+r.sgSource,0),4);
  assert.equal(rows.filter(r=>r.status===403).length,2);
  assert.ok(!JSON.stringify(rows).includes('private'));
});
