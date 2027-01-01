import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {d1} from './sqlite.mjs';
import {publicRoutes,pollReader} from './public.mjs';
import {serve} from './server.mjs';

const source=readFileSync(new URL('../cloudflare-visitor/worker.js',import.meta.url));
const {default:visitor}=await import('data:text/javascript;base64,'+source.toString('base64'));
const state={
  active:{poll:'second',options:[{id:'first',label:'A'},{id:'last',label:'B'}],
    title:'Choose',counts:{first:1,last:3},manual:{first:0,last:0},created:'2027-01-01T00:00:00Z',closed:null},
  settings:{announcement:'',links:[]},v2:{opening:'shopfronts',shortcuts:[],tools:[]}};
const origin='https://coolcode.ca';

test('many browser requests share one real Worker response every five minutes, without caller credentials',async t=>{
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  const env={DB:d1(db)};
  let clock=1000;
  const calls=[];
  const read=pollReader((url,init)=>{
    calls.push({url,init});
    return visitor.fetch(new Request(url,init),env);
  },()=>clock);
  const responses=await Promise.all(Array.from({length:120},read));
  assert.equal(calls.length,1);
  const {url,init}=calls[0];
  assert.equal(url,'https://coolcode-visitor-api.jeffdyer.workers.dev/poll');
  assert.equal(init.headers.Origin,origin);
  assert.equal(init.credentials,'omit');
  assert.equal(init.redirect,'error');
  assert.ok(responses.every(r=>r.status===200 && r.headers.get('Access-Control-Allow-Origin')===origin));
  const data=await responses[0].json();
  assert.equal(data.active.poll,'expand-1');
  assert.ok(!('choice' in data.active));
  db.exec("UPDATE community_polls SET closed='now'");
  clock+=299999;
  assert.equal((await (await read()).json()).active.poll,'expand-1');
  assert.equal(calls.length,1);
  clock++;
  assert.equal((await (await read()).json()).active,null);
  assert.equal(calls.length,2);
});

test('failed refresh preserves dated totals for 30 minutes with bounded retries',async()=>{
  let clock=0,calls=0;
  const read=pollReader(()=>{
    if(calls++)throw Error('offline');
    return Response.json(state);
  },()=>clock);
  await read();
  clock=300000;
  for(let i=0;i<10;i++)assert.deepEqual(await (await read()).json(),{...state,ageSeconds:300});
  assert.equal(calls,2);
  clock=1800001;
  assert.equal((await read()).status,503);
  assert.equal(calls,3);
});

test('a private, malformed or oversized upstream response is never shared',async()=>{
  for(const body of [{...state,token:'private'},{...state,active:{...state.active,choice:'first'}},
    {...state,active:{...state.active,counts:{first:1,last:3,id:'private'}}},
    {...state,settings:{...state.settings,private:'secret'}},
    {...state,settings:{...state.settings,announcement:'a'.repeat(16384)}},{active:null},{}]){
    const result=await pollReader(()=>Response.json(body))();
    assert.equal(result.status,503);
    assert.equal(await result.text(),'');
  }
});

test('proxy checks protect poll GET and pending refresh lets reporting through',async t=>{
  const original=globalThis.fetch;
  const release=Promise.withResolvers();
  t.mock.method(globalThis,'fetch',()=>release.promise);
  const store={ready:()=>false};
  const handler=publicRoutes(store);
  const headers={'x-cc-peer':'173.245.48.1',origin};
  const started=Promise.withResolvers();
  const server=serve(store,{},async(...args)=>{
    if(args[0]==='/poll' && args[1]==='GET')started.resolve();
    return handler(...args);
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  t.after(()=>server.close());
  const base='http://127.0.0.1:'+server.address().port;
  assert.equal((await original(base+'/poll?choice=abc',{headers})).status,404);
  assert.equal((await original(base+'/poll',{headers,method:'POST'})).status,405);
  assert.equal((await original(base+'/poll',{headers:{...headers,origin:'https://other.test'}})).status,403);
  assert.equal((await original(base+'/poll',{headers:{origin}})).status,403);
  const pending=original(base+'/poll',{headers});
  await started.promise;
  try{
    const total=await original(base+'/total',{headers,signal:AbortSignal.timeout(1000)});
    assert.equal(total.status,503);
  }finally{release.resolve(Response.json(state));}
  assert.equal((await pending).status,200);
});
