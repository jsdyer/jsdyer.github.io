import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';

const src=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
const endpoint='https://worker.example/api/shieldcheck/compare', origin='https://coolcode.ca';
function request(input={domain:'www.google.com'},method='POST',headers={},suffix='') {
  return new Request(endpoint+suffix,{method,headers:{Origin:origin,'Content-Type':'application/json',
    'CF-Connecting-IP':'192.0.2.42',...headers},body:method==='POST'?JSON.stringify(input):undefined});
}
function storage(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec('CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT); CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client))');
  return {sql,DB:{
    prepare(query){return {bind(...args){this.args=args;return this;},
      exec(){return sql.prepare(query).all(...(this.args||[]))},
      async first(column){const row=this.exec()[0];return column?row?.[column]:row}}},
    async batch(statements){return statements.map(s=>s.exec())}
  }};
}
test('only one public hostname in a bounded same-site JSON POST can reach the resolver path',async t=>{
  const network=t.mock.method(globalThis,'fetch',()=>{throw Error('unexpected');});
  const pre=await worker.fetch(request({},'OPTIONS'),{});
  assert.equal(pre.status,204);
  assert.equal(pre.headers.get('access-control-allow-origin'),origin);
  for(const [r,status] of [
    [request({},'POST',{Origin:'https://elsewhere.ca'}),403],[request({},'GET'),405],
    [request({},'POST',{'Content-Type':'text/plain'}),415],[request({},'POST',{},'?name=x'),400],
    [request({domain:'x'.repeat(600)}),413],[request({domain:'google.com',url:'https://evil.org'}),400],
    ...['a','1.1.1.1','a.lan','a.home.arpa','a.onion','https://www.google.com','user@google.com',
      'a..ca','a-.ca','-a.ca','a.ca/','a.ca?x','a.ca:443','a.ca\n','x'.repeat(64)+'.ca',null,[]]
      .map(domain=>[request({domain}),400])
  ]) assert.equal((await worker.fetch(r,{})).status,status);
  assert.equal(network.mock.callCount(),0);
});

test('sends fixed DNS-only POSTs, validates reply questions, isolates failures and never stores names',async t=>{
  const env=storage(t), calls=[];
  const packet=Buffer.from('0000010000010000000000010377777706676f6f676c65026361000001000100002904d0000000000000','hex');
  const reply=Buffer.from(packet);reply[2]=0x81;reply[3]=0x83;
  const dns=body=>new Response(body,{headers:{'Content-Type':'application/dns-message'}});
  const fake=[
    ()=>dns(reply),()=>new Response('bad',{status:503}),()=>{throw Error('never expose private info');},
    ()=>dns(new Uint8Array(17000)),()=>dns(packet),()=>new Response('html'),
    ()=>{const wrong=Buffer.from(reply);wrong[13]=120;return dns(wrong);},()=>dns(reply)
  ];
  t.mock.method(globalThis,'fetch',async(url,options)=>{calls.push([url,options]);return fake.shift()();});
  const r=await worker.fetch(request({domain:'WWW.Google.ca'},'POST',{Authorization:'secret',Cookie:'private'}),env);
  assert.equal(r.status,200);
  assert.equal(r.headers.get('cache-control'),'no-store');
  const {domain,answers}=await r.json();
  assert.equal(domain,'www.google.ca');
  assert.equal(calls.length,8);
  assert.equal(Object.keys(answers).length,8);
  assert.equal(answers['cira-private'],reply.toString('base64'));
  assert.equal(answers.quad9,reply.toString('base64'));
  assert.deepEqual(answers['cira-protected'],{error:'http_503'});
  assert.deepEqual(answers['cira-family'],{error:'unavailable'});
  assert.equal(Object.values(answers).filter(a=>a.error==='invalid_response').length,4);
  for(const [url,options] of calls) {
    assert.match(url,/^https:\/\/[a-z0-9.-]+\/dns-query$/);
    assert.equal(options.method,'POST');
    assert.equal(options.redirect,'manual');
    assert.equal(options.headers['Content-Type'],'application/dns-message');
    assert(!options.headers.Authorization&&!options.headers.Cookie);
    assert.deepEqual(Buffer.from(options.body),packet);
  }
  const counters=env.sql.prepare('SELECT * FROM limits').all();
  assert.equal(counters.length,2);
  assert.doesNotMatch(JSON.stringify(counters),/google|192\.0\.2\.42/);
});
test('network and shared budgets stop requests before upstream work',async t=>{
  t.mock.timers.enable({apis:['Date'],now:Date.UTC(2026,11,5,0,0,12)});
  const env=storage(t), network=t.mock.method(globalThis,'fetch',async()=>new Response('',{status:503}));
  for(let i=0;i<30;i++) assert.equal((await worker.fetch(request(),env)).status,200);
  const throttled=await worker.fetch(request(),env);
  assert.equal(throttled.status,429);
  assert.equal(throttled.headers.get('retry-after'),'48');
  env.sql.exec("UPDATE limits SET hits=180 WHERE client='total'");
  assert.equal((await worker.fetch(request(undefined,'POST',{'CF-Connecting-IP':'192.0.2.43'}),env)).status,429);
  assert.equal(network.mock.callCount(),30*8);
  t.mock.timers.tick(60000);
  assert.equal((await worker.fetch(request(),env)).status,200);
});
