import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {registerHooks} from 'node:module';
import {DatabaseSync} from 'node:sqlite';
import {archiveDb} from '../services/cloudflare-edge/archive-db.mjs';
import {collect,unpack} from '../services/cloudflare-edge/collector.mjs';
import {Store} from '../services/reporting-vps/store.mjs';
import {receiver} from '../services/reporting-vps/server.mjs';
import {d1} from '../services/reporting-vps/sqlite.mjs';

const hook=registerHooks({
  resolve(specifier,context,next){
    if(specifier!=='cloudflare:workers')return next(specifier,context);
    const stub='export class DurableObject {constructor(ctx,env){this.ctx=ctx;this.env=env}}';
    return {url:'data:text/javascript,'+encodeURIComponent(stub),shortCircuit:true};
  }
});
const {default:worker,ArchiveClock}=await import('../services/cloudflare-edge/worker.mjs').finally(()=>hook.deregister());
const schema=readFileSync(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8');
const endpoint='https://intake.coolcode.ca/coolcode-intake/v1';
const secret='a'.repeat(64);
const minute=60000;
const launch=Date.parse('2026-12-25T07:20Z');
const view={clientRequestPath:'/',userAgent:'Googlebot',edgeResponseStatus:200,
  sampleInterval:1,requests:'30',bytes:'3100'};
const get=(env,route='crawlers')=>worker.fetch(new Request('https://archive.example/public/'+route,
  {headers:{Authorization:'private caller'}}),env,{waitUntil(){}});
function setup(t){
  const sqlite=new DatabaseSync(':memory:');
  sqlite.exec(schema);
  t.after(()=>sqlite.close());
  const db=d1(sqlite),calls=[],alarms=[],state=new Map();
  // Exercise the real signature check, operations dispatcher, SQL authorizer
  // and transaction wrapper. Only the verified database is an in-memory fixture.
  const store=Object.assign(Object.create(Store.prototype),{ready:()=>true,operations:sqlite});
  const receive=receiver(store,{visitor:secret,robot:'b'.repeat(64)});
  const storage={get:key=>state.get(key),put:(key,value)=>state.set(key,value),
    setAlarm:ms=>alarms.push(ms),getAlarm:()=>alarms.at(-1)??null};
  const env={STORAGE_MODE:'vps',REPORTING_VPS:endpoint+'#'+secret,
    CLOCK:{getByName:()=>({arm(){}})}};
  let d1Access=0;
  Object.defineProperty(env,'ARCHIVE',{get(){d1Access++;return db;}});
  const send=async(url,init)=>{
    assert.equal(url,endpoint);
    assert.equal(init.method,'POST');
    assert.equal(init.redirect,'manual');
    const headers=new Headers(init.headers);
    assert.equal(headers.has('authorization'),false);
    const {v,op,items}=JSON.parse(init.body);
    assert.equal(v,1);assert.equal(op,'operations');
    assert.ok(Buffer.byteLength(init.body)<=1048576);
    calls.push(items);
    return Response.json(await receive(headers,init.body));
  };
  const transport=t.mock.method(globalThis,'fetch',send);
  return {env,clock:new ArchiveClock({storage},env),d1Access:()=>d1Access,calls,state,alarms,sqlite,send,transport};
}

test('staging a secret leaves D1 active, pausing holds every cursor and the existing alarm resumes on the VPS',async t=>{
  const {clock,state,alarms,env,d1Access,calls,sqlite}=setup(t);
  t.mock.method(Date,'now',()=>launch);
  delete env.STORAGE_MODE;
  assert.deepEqual((await (await get(env)).json()).days,[]);
  assert.equal(calls.length,0);
  assert.equal(d1Access(),1);
  await clock.arm();
  const queries=[];
  env.ANALYTICS_SQL={query({query}){
    queries.push(query);
    return {data:query.includes('events.httpRequests')?[view]:[]};
  }};
  env.STORAGE_MODE='paused';
  const saved=[...state];
  await clock.alarm();
  assert.deepEqual(alarms,[launch+1000,launch+120000]);
  assert.deepEqual([...state],saved);
  assert.equal(queries.length,0);
  assert.equal(calls.length,0);
  assert.equal(d1Access(),1);
  assert.equal((await get(env)).status,200);
  assert.equal(d1Access(),2);
  env.STORAGE_MODE='vps';
  await clock.alarm();
  assert.equal(d1Access(),2);
  const row=sqlite.prepare('SELECT * FROM edge_days').get();
  assert.equal(row.until_ms,launch-8*minute);
  assert.equal((await unpack(row.packed)).requests,30);
  assert.equal(sqlite.prepare('SELECT tick_ms FROM edge_clock').get().tick_ms,launch);
  const queriesSent=calls.flat().map(item=>item[0]).join('\n');
  for(const table of ['edge_sharing_days','edge_ai_sample_days','edge_resource_days','edge_pattern_private']){
    assert.match(queriesSent,new RegExp(table));
  }
});

test('all public readers use signed operations and retain the release delay',async t=>{
  const {env,sqlite,d1Access,calls}=setup(t);
  t.mock.method(Date,'now',()=>Date.parse('2027-01-03T00:00Z'));
  const add=sqlite.prepare('INSERT INTO edge_days(day,until_ms,limited,packed,published) VALUES(?,?,0,?,?)');
  for(const day of ['2027-01-01','2027-01-02'])
    add.run(day,Date.parse(day)+86400000,'private',JSON.stringify({day,bots:[]}));
  for(const path of ['crawlers','trails','studies','behaviour','patterns','http-cases']){
    const before=calls.length;
    const response=await get(env,path);
    assert.equal(response.status,200,path);
    assert.equal(response.headers.get('Cache-Control'),'public, max-age=600');
    const body=await response.text();
    assert.doesNotMatch(body,/private|2027-01-02/);
    if(['crawlers','trails'].includes(path))assert.match(body,/2027-01-01/);
    assert.ok(calls.length>before);
  }
  assert.equal(d1Access(),0);
});

test('missing settings, incomplete acknowledgements and outages never re-open D1 or publish an empty day',async t=>{
  const {env,transport,d1Access}=setup(t);
  for(const value of [undefined,'',endpoint+'#wrong',endpoint+'#'+secret+'#extra','https://elsewhere.invalid/#'+secret]){
    env.REPORTING_VPS=value;
    assert.equal((await get(env)).status,503);
  }
  env.REPORTING_VPS=endpoint+'#'+secret;
  env.STORAGE_MODE='unexpected';
  assert.equal((await get(env)).status,503);
  assert.equal(transport.mock.callCount(),0);
  env.STORAGE_MODE='vps';
  env.REPORTING_VPS=endpoint+'#'+'b'.repeat(64); // RobotWatch has no operations permission.
  assert.equal((await get(env)).status,503);
  env.REPORTING_VPS=endpoint+'#'+secret;
  for(const failure of [()=>Response.json({results:[]}),()=>Response.json({results:[{success:false,results:[]}]}),
    ()=>new Response('private details',{status:503}),()=>{throw Error('private details');}]){
    transport.mock.mockImplementation(failure);
    const response=await get(env);
    assert.equal(response.status,503);
    assert.equal(response.headers.get('Cache-Control'),'no-store');
    assert.doesNotMatch(await response.text(),/private details|days|secret/);
  }
  assert.equal(d1Access(),0);
});

test('a failed alarm leaves the original wake-up and cursors intact until the VPS responds',async t=>{
  const {env,clock,transport,send,d1Access,alarms,state,sqlite}=setup(t);
  t.mock.method(Date,'now',()=>launch);
  const messages=[];
  t.mock.method(console,'error',message=>messages.push(message));
  env.ANALYTICS_SQL={query:()=>({data:[]})};
  const saved=env.REPORTING_VPS;
  delete env.REPORTING_VPS;
  await clock.alarm();
  assert.equal(transport.mock.callCount(),0);
  env.REPORTING_VPS=saved;
  transport.mock.mockImplementation(()=>{throw Error('private request detail');});
  await clock.alarm();
  assert.deepEqual(alarms,[launch+120000,launch+120000]);
  assert.equal(state.size,0);
  assert.equal(sqlite.prepare('SELECT count(*) AS n FROM edge_clock').get().n,0);
  assert.doesNotMatch(messages.join(' '),/private request|SELECT|https|[a-f0-9]{64}/i);
  transport.mock.mockImplementation(send);
  await clock.alarm();
  assert.equal(sqlite.prepare('SELECT tick_ms FROM edge_clock').get().tick_ms,launch);
  assert.equal(d1Access(),0);
});

test('a lost write acknowledgement reuses the saved HTTP cursor and dependent changes stay atomic',async t=>{
  const {env,send,transport,sqlite,d1Access}=setup(t);
  const db=archiveDb(env);
  const source=async()=>[view];
  transport.mock.mockImplementation(async(url,init)=>{
    const response=await send(url,init);
    if(init.body.includes('INSERT INTO edge_days'))throw Error('Lost reply');
    return response;
  });
  await assert.rejects(collect({ARCHIVE:db},launch,source));
  transport.mock.mockImplementation(send);
  await collect({ARCHIVE:db},launch,source);
  const saved=await db.prepare('SELECT packed FROM edge_days').first('packed');
  assert.equal((await unpack(saved)).requests,30);
  const insert=db.prepare('INSERT INTO edge_clock VALUES(1,?,?)').bind(launch,'zone');
  await assert.rejects(db.batch([insert,insert]));
  assert.equal(sqlite.prepare('SELECT count(*) AS n FROM edge_clock').get().n,0);
  assert.equal((await insert.run()).meta.changes,1);
  assert.equal((await db.prepare('UPDATE edge_clock SET result=? WHERE tick_ms<?').bind('idle',launch).run()).meta.changes,0);
  await assert.rejects(db.batch([archiveDb(env).prepare('SELECT day FROM edge_days')]));
  await assert.rejects(db.prepare('SELECT ?').bind(NaN).all());
  assert.equal(d1Access(),0);
});

test('large backfills fit the receiver limit without splitting an individual day',async t=>{
  const {env,sqlite,calls}=setup(t);
  const db=archiveDb(env);
  const rows=[1,2,3].map(n=>db.prepare('INSERT INTO edge_ai_sample_days VALUES(?,?,?)')
    .bind('2027-01-0'+n,n,JSON.stringify({daily:'x'.repeat(380000)})));
  await db.saveDays(rows);
  assert.deepEqual(calls.map(batch=>batch.length),[2,1]);
  assert.equal(sqlite.prepare('SELECT count(*) n FROM edge_ai_sample_days').get().n,3);
});
