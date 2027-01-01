import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
const source=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8')+
  '\nexport {routeSample,saveRouteSample};';
const {default:worker,routeSample,saveRouteSample}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const env={REPORTING_VPS:'https://test.invalid/coolcode-intake/v1#'+'a'.repeat(64)};
test('record only route aggregates on SQLite, no D1 request writes, gate private results',async t=>{
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  const jobs=[],ctx={waitUntil:p=>jobs.push(p)};
  let n=0;
  t.mock.method(globalThis,'fetch',async (_,request)=>{
    n++;
    const {op,items}=JSON.parse(request.body);
    assert.equal(op,'batch');
    assert.doesNotMatch(request.body,/sensitive|private-value/);
    return Response.json({results:items.map(([sql,args])=>({results:db.prepare(sql).all(...args)}))});
  });
  async function invoke(path,method,colo,country,headers={}){
    const req=new Request('https://worker.invalid'+path,{method,headers});
    req.cf={colo,country};
    const res=await worker.fetch(req,env,ctx);
    await Promise.all(jobs);
    return res.status;
  }
  assert.equal(await invoke('/poll','OPTIONS','SIN','US',{Origin:'https://coolcode.ca'}),204);
  assert.equal(await invoke('/poll','OPTIONS','SIN','SG',{Origin:'https://coolcode.ca'}),204);
  assert.equal(await invoke('/sensitive?secret=private-value','PUT','YVR','SG'),404);
  assert.equal(await invoke('/event','POST','YVR','CA'),403);
  assert.equal(await invoke('/event','POST','YVR','CA',{DNT:'1'}),403);
  assert.equal(n,4);
  assert.equal(await invoke('/admin/vps?routes=1h','GET','YVR','CA'),401);
  const report=await routeSample(env,'1h');
  assert.equal(report.rows.length,4);
  assert.deepEqual(report.rows[0],{route:'/poll',method:'OPTIONS',status:204,calls:2,singapore:2,sgSource:1,siteOrigin:2,repeats:0,pageviews:0});
  assert.ok(report.rows.some(r=>r.route==='/other'&&r.method==='OTHER'));
  const later=await routeSample(env,'24h',Date.now()+90000000);
  assert.equal(later.first,null);assert.deepEqual(later.rows,[]);
  const edge=new DatabaseSync(':memory:');t.after(()=>edge.close());
  await saveRouteSample({...env,DB:{prepare:sql=>({bind:x=>()=>edge.prepare(sql).run(x),run:()=>edge.exec(sql)}),
    batch:async([schema,insert])=>{schema.run();insert();}}});
  assert.equal(JSON.parse(edge.prepare('SELECT sample FROM worker_route_status').get().sample).rows.length,4);
});
test('older endpoint preflight caching and finite type buckets leave the emergency endpoint alone',async t=>{
  const db=new DatabaseSync(':memory:');t.after(()=>db.close());
  const jobs=[],ctx={waitUntil:p=>jobs.push(p)};
  t.mock.method(globalThis,'fetch',async (_,request)=>{
    const {items}=JSON.parse(request.body);
    assert.doesNotMatch(request.body,/sensitive|private-value/);
    return Response.json({results:items.map(([sql,args])=>({results:db.prepare(sql).all(...args)}))});
  });
  for(const path of ['/event','/event-backup','/admin/vps']){
    const req=new Request('https://worker.invalid'+path,{method:'OPTIONS',
      headers:{Origin:'https://coolcode.ca','Access-Control-Request-Headers':'sensitive, private-value'}});
    req.cf={colo:'SIN',country:'SG'};
    const res=await worker.fetch(req,env,ctx);
    assert.equal(res.headers.get('Access-Control-Max-Age'),path==='/event'?'7200':'600');
  }
  const req=new Request('https://worker.invalid/event',{method:'POST',headers:{Origin:'https://coolcode.ca',
    'Content-Type':'text/plain'},body:JSON.stringify({type:'missing'})});
  req.cf={colo:'LHR',country:'GB'};
  assert.equal((await worker.fetch(req,env,ctx)).status,204);
  await Promise.all(jobs);
  const sample=await routeSample(env,'1h');
  assert.deepEqual(sample.legacy.map(r=>[r.kind,r.format,r.calls]).sort(),[['missing','plain',1],['preflight','other-header',1]]);
});
test('failed diagnostics cannot turn an accepted response into a retry storm',async t=>{
  const jobs=[],ctx={waitUntil:p=>jobs.push(p)};
  const calls=t.mock.method(globalThis,'fetch',async()=>{throw Error('offline');});
  for(let i=0;i<2;i++){
    const req=new Request('https://worker.invalid/event-backup',{method:'OPTIONS',headers:{Origin:'https://coolcode.ca'}});
    req.cf={colo:'SIN',country:'SG'};
    assert.equal((await worker.fetch(req,env,ctx)).status,204);
    await Promise.all(jobs);
  }
  assert.equal(calls.mock.callCount(),1);
});
