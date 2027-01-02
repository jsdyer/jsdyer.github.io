// Rehearse the opt-in release in an isolated checkout. No request hits a server.
import test, {after} from 'node:test';
import assert from 'node:assert/strict';
import {copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname, join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';

const root=mkdtempSync(join(tmpdir(),'cc-metrics-'));
after(()=>rmSync(root,{recursive:true,force:true}));
const script='services/reporting-vps/enable_direct.py';
for (const file of [script,'metrics/bridge.html','metrics/bridge.mjs','metrics/referral-site.mjs',
  'metrics/referral-suffixes.mjs','assets/service.mjs','assets/page-count.mjs','v2/assets/retro.js',
  'admin/count-check.mjs','tests/count-check.test.mjs','tests/retro_browser.py','tests/report_browser.py',
  'scripts/audit_pageviews.py']) {
  const filePath=join(root,file);
  mkdirSync(dirname(filePath),{recursive:true});
  copyFileSync(new URL('../'+file,import.meta.url),filePath);
}
const read=file=>readFileSync(join(root,file),'utf8');
const run=(...args)=>execFileSync('python3',['-I','-B',script,...args],{cwd:root,encoding:'utf8'});
const original=read('metrics/bridge.mjs'), service=read('assets/service.mjs');
assert.match(run(),/No files written/);
assert.equal(read('metrics/bridge.mjs'),original);
run('--verified');
assert.match(run('--verified'),/Updated 0 site files/);
const backup='https://api.coolcode.ca/event-backup';
const intake='https://intake.coolcode.ca';
const url=path=>pathToFileURL(join(root,path)).href;

test('activation pins bridge and anonymous totals, leaving unrelated routes intact',async t=>{
  assert.equal(read('assets/service.mjs'),service);
  assert.equal((await import(url('assets/service.mjs'))).SERVICE,'https://api.coolcode.ca');
  assert.ok(read('metrics/bridge.html').includes(`content="connect-src 'self' ${intake}/event ${backup} https://api.coolcode.ca/share-office https://api.coolcode.ca/share-ai"`));
  assert.ok(!read('metrics/bridge.mjs').includes('assets/service.mjs'));
  assert.ok(read('assets/page-count.mjs').includes('coolcode-preview-counter.jeffdyer.workers.dev/total'));
  for(const file of ['v2/assets/retro.js','admin/count-check.mjs'])
    assert.ok(read(file).includes('page-count.mjs?v=6'));
  const {publicCount}=await import(url('assets/page-count.mjs'));
  const calls=[];
  t.mock.method(globalThis,'fetch',async (address,options)=>{
    calls.push(address);
    assert.equal(options.credentials,'omit');
    assert.equal(options.referrerPolicy,'no-referrer');
    assert.equal(options.redirect,'error');
    throw Error('broken connection');
  });
  await assert.rejects(publicCount(),/broken connection/);
  assert.deepEqual(calls,[intake+'/total','https://coolcode-preview-counter.jeffdyer.workers.dev/total']);
});

let page=0;
const event={type:'impression',variant:'a',tool:'depotfinder',experiment:'featured'};
async function open(t,reply){
  const calls=[],navigator={};
  const parent={location:{origin:'https://coolcode.ca'},navigator};
  globalThis.location=parent.location;
  globalThis.window={top:parent,parent};
  t.after(()=>{delete globalThis.location;delete globalThis.window;});
  t.mock.timers.enable({apis:['setTimeout']});
  t.mock.method(globalThis,'fetch',async (address,options)=>{
    calls.push({address,options});
    return reply(calls.length,options);
  });
  await import(url('metrics/bridge.mjs')+'?case='+ ++page);
  const send=()=>window.countToolEvent({...event});
  const advance=async ms=>{
    await new Promise(resolve=>setImmediate(resolve));
    t.mock.timers.tick(ms);
    await new Promise(resolve=>setImmediate(resolve));
  };
  return {calls,navigator,send,advance};
}

test('ambiguous response retries the same event once. A fresh event gets a different ID',async t=>{
  const {calls,send,advance}=await open(t,n=>{
    if(n===1)throw Error('lost acknowledgement');
    return {status:503,ok:false};
  });
  send();
  await advance(1500);
  await advance(60000);
  assert.equal(calls.length,3);
  send();
  assert.equal(calls.length,4);
  assert.deepEqual(calls.map(c=>c.address), [intake+'/event',intake+'/event',backup,intake+'/event']);
  for(const {options} of calls){
    assert.equal(options.method,'POST');
    assert.equal(options.credentials,'omit');
    assert.equal(options.referrerPolicy,'no-referrer');
    assert.equal(options.redirect,'error');
    assert.equal(options.keepalive,true);
    assert.deepEqual(JSON.parse(options.body),event);
    assert.deepEqual(Object.keys(options.headers),['Content-Type']);
    assert.match(options.headers['Content-Type'],/^text\/plain;cc=[\da-f]{8}-[\da-f]{4}-4[\da-f]{3}-[89ab][\da-f]{3}-[\da-f]{12}$/);
  }
  assert.equal(calls[0].options.body,calls[1].options.body);
  assert.deepEqual(calls[0].options.headers,calls[1].options.headers);
  assert.deepEqual(calls[1].options.headers,calls[2].options.headers);
  assert.notDeepEqual(calls[2].options.headers,calls[3].options.headers);
});

test('a timeout retries once and a rate limit never retries',async t=>{
  const {calls,send,advance}=await open(t,(n,{signal})=>n===1?
    new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(Error('timeout')))):
    {ok:false,status:429});
  send();
  await advance(8001);
  await advance(1500);
  assert.equal(calls.length,2);
  assert.deepEqual(calls[0].options.headers,calls[1].options.headers);
  send();
  await advance(60000);
  assert.equal(calls.length,3);
});

test('opt-outs prevent initial and pending delivery',async t=>{
  const {calls,navigator,send,advance}=await open(t,()=>({ok:false,status:503}));
  for(const [name,value] of [['doNotTrack','1'],['globalPrivacyControl',true]]) {
    const count=calls.length;
    send();
    navigator[name]=value;
    send();
    await advance(1500);
    assert.equal(calls.length,count+1);
    delete navigator[name];
  }
});

test('older Web Crypto produces one v4 ID per event and reuses it only on retry',async t=>{
  const {calls,send,advance}=await open(t,n=>({ok:n>1,status:n>1?204:503}));
  const cryptoDescriptor=Object.getOwnPropertyDescriptor(globalThis,'crypto');
  const getRandomValues=globalThis.crypto.getRandomValues.bind(globalThis.crypto);
  t.after(()=>Object.defineProperty(globalThis,'crypto',cryptoDescriptor));
  Object.defineProperty(globalThis,'crypto',{configurable:true,value:{getRandomValues}});
  send();
  await advance(1500);
  send();
  assert.equal(calls.length,3);
  const ids=calls.map(c=>c.options.headers['Content-Type']);
  for(const id of ids)assert.match(id,/^text\/plain;cc=[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  assert.equal(ids[0],ids[1]);
  assert.notEqual(ids[0],ids[2]);
});

test('a public snapshot retains its review timestamp and is read only on transient failure',async t=>{
  const {publicCount}=await import(url('assets/page-count.mjs'));
  const latest='2027-01-01', checked=latest+'T08:00:00.000Z';
  const saved={views:82,first:latest,last:latest};
  const calls=[];
  let code=503;
  t.mock.method(globalThis,'fetch',async (address,options)=>{
    calls.push(address);
    assert.equal(options.credentials,'omit');
    assert.equal(options.referrerPolicy,'no-referrer');
    if(address===intake+'/total'&&code!==200)return new Response(null,{status:code});
    return Response.json({...saved,opens:{...saved,views:17,checked}});
  });
  const data=await publicCount();
  assert.equal(data.opens.checked,checked);
  assert.equal(data.backup,true);
  code=429;
  await assert.rejects(publicCount(),/unavailable/);
  code=200;
  assert.equal((await publicCount()).backup,false);
  assert.deepEqual(calls,[intake+'/total','https://coolcode-preview-counter.jeffdyer.workers.dev/total',intake+'/total',intake+'/total']);
});
