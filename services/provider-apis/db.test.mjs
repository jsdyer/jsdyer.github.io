// Exercise the built Worker, including the D1 queries and the adapter's credential boundary.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import worker from './mobility.mjs';

const pair = ['DB_CLIENT_ID','DB_CLIENT_SECRET'];
const fixture = {stationnumber:1071,name:'Berlin Hbf',facilities:[
  {stationnumber:1071,equipmentnumber:500,type:'ELEVATOR',state:'ACTIVE',description:'Gleis 1',geocoordX:13.1,operationalResumeDate:'2026-12-20'},
  {stationnumber:1071,equipmentnumber:501,type:'ELEVATOR',state:'INACTIVE',stateExplanation:'MAINTENANCE',operationalResumeDate:'2026-12-20'},
  {stationnumber:1071,equipmentnumber:502,type:'ESCALATOR',state:'UNKNOWN'}
]};
const route='/facilities?station=1071';
function setup(t){
  const sqlite=new DatabaseSync(':memory:');
  t.after(()=>sqlite.close());
  const statement=(sql,params=[])=>({
    bind:(...args)=>statement(sql,args),
    first:async col=>{
      const row=sqlite.prepare(sql).get(...params);
      return (col?row?.[col]:row)??null;
    },
    all:async()=>({results:sqlite.prepare(sql).all(...params)}),
    run:async()=>sqlite.prepare(sql).run(...params)
  });
  const env={DB_CLIENT_ID:'fixture-id-9a1e',DB_CLIENT_SECRET:'fixture-secret-980p',
    API_BUDGET:{prepare:statement,batch:batch=>Promise.all(batch.map(s=>s.run()))}};
  const calls=[];
  const ctx={env,calls,answer:()=>Response.json(fixture)};
  t.mock.method(globalThis,'fetch',async(url,init)=>{
    calls.push({url,init});
    return ctx.answer();
  });
  ctx.get=async(path=route,status=200)=>{
    const res=await worker.fetch(new Request('https://worker.example'+path,{headers:{Origin:'https://coolcode.ca'}}),env);
    const text=await res.text();
    for (const k of pair) if(env[k])assert.ok(!text.includes(env[k]));
    assert.equal(res.status,status,text.slice(0,64));
    return JSON.parse(text);
  };
  ctx.health=async()=>(await ctx.get('/api-health.json')).filter(r=>pair.includes(r.key));
  return ctx;
}

test('FaSta permits known station numbers only and keeps query parameters off the provider URL',async t=>{
  const c=setup(t);
  for(const q of ['','?station=0','?station=1071&station=1071','?station=01071','?station=1071/path','?station=1071&test=1','?station=1']){
    assert.equal((await c.get('/facilities'+q,400)).error.code,'bad_request');
  }
  assert.equal(c.calls.length,0);
  const sample=await c.get();
  assert.equal(sample.station,1071);
  assert.equal(sample.name,'Berlin Hbf');
  assert.deepEqual(sample.results.map(r=>r.state),['ACTIVE','INACTIVE','UNKNOWN']);
  assert.deepEqual(sample.results.map(r=>r.plannedReturn),[null,'2026-12-20',null]);
  assert.equal(sample.results[1].reason,'MAINTENANCE');
  assert.equal(sample.results[0].geocoordX,undefined);
  assert.deepEqual(await c.get(),sample);
  assert.equal(c.calls.length,1);
  const {url,init}=c.calls[0];
  assert.equal(String(url),'https://apis.deutschebahn.com/db-api-marketplace/apis/fasta/v2/stations/1071');
  assert.equal(init.redirect,'manual');
  const headers=new Headers(init.headers);
  assert.equal(headers.get('DB-Client-ID'),c.env.DB_CLIENT_ID);
  assert.equal(headers.get('DB-Api-Key'),c.env.DB_CLIENT_SECRET);
  const health=await c.health();
  assert.equal(health.length,2);
  assert.ok(health.every(r=>r.status==='ok'&&r.checkedAt&&r.checkedAt===r.lastSuccessAt&&r.checkedAt===health[0].checkedAt));
});

test('Both FaSta credentials are required and a refusal is visible for each key',async t=>{
  const c=setup(t);
  for(const k of pair){
    const saved=c.env[k];
    delete c.env[k];
    assert.equal((await c.get(route,503)).error.code,'missing');
    assert.equal((await c.health()).find(r=>r.key===k).status,'missing');
    c.env[k]=saved;
  }
  assert.equal(c.calls.length,0);
  c.answer=()=>new Response(c.env.DB_CLIENT_SECRET,{status:403});
  assert.equal((await c.get(route,502)).error.code,'rejected');
  assert.deepEqual((await c.health()).map(r=>r.status),['rejected','rejected']);
});

for(const [label,patch] of Object.entries({
  'missing list':v=>delete v.facilities,
  'empty':v=>v.facilities=[],
  'wrong station':v=>v.stationnumber=2545,
  'duplicate':v=>v.facilities.push(v.facilities[0]),
  'wrong facility':v=>v.facilities[0].stationnumber=2545,
  'out-of-schema state':v=>v.facilities[0].state='yes',
  'reflected ID':(v,c)=>v.name=c.env.DB_CLIENT_ID,
  'reflected key':(v,c)=>v.facilities[1].stateExplanation=c.env.DB_CLIENT_SECRET
})){
  test('FaSta rejects '+label,async t=>{
    const c=setup(t);
    const data=structuredClone(fixture);
    patch(data,c);
    c.answer=()=>Response.json(data);
    assert.equal((await c.get(route,502)).error.code,'invalid');
  });
}
