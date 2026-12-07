import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const code = await readFile(new URL('../services/cloudflare-visitor/worker.js', import.meta.url), 'utf8');
const {default: worker} = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));
const tools = [...JSON.parse(await readFile(new URL('../data/tools.json', import.meta.url), 'utf8')),
  ...JSON.parse(await readFile(new URL('../data/unlisted-tools.json', import.meta.url), 'utf8'))];

test('live-registry returns public and unlisted measured IDs without touching the database', async () => {
  const response = await worker.fetch(new Request('https://worker.example/registry'), {});
  assert.equal(response.status, 200);
  assert.deepEqual((await response.json()).tool_ids, tools.map(t => t.id).sort());
});

test('every registered tool event is accepted against a fake database', async () => {
  let writes = 0;
  const statement = {bind(){return this;}, async first(field){return field === 'secret' ? 'test-salt' : {hits:1};},
    async run(){}, async all(){return {results:[]};}};
  const DB = {prepare(){return statement;},async batch(){writes++;}};
  for (const tool of tools) {
    const response = await worker.fetch(new Request('https://worker.example/event', {
      method:'POST', headers:{Origin:'https://coolcode.ca','Content-Type':'application/json'},
      body:JSON.stringify({tool:tool.id,type:'pageview'})}), {DB});
    assert.equal(response.status, 204, tool.id);
  }
  assert.equal(writes, tools.length);
});

test('unknown IDs and foreign origins remain rejected without writes', async () => {
  for (const [origin,tool,status] of [['https://coolcode.ca','unregistered',400], ['https://example.com','translink',403]]) {
    const response = await worker.fetch(new Request('https://worker.example/event', {
      method:'POST',headers:{Origin:origin,'Content-Type':'application/json'},
      body:JSON.stringify({tool,type:'pageview'})}), {});
    assert.equal(response.status,status);
  }
});

test('invalid UTF-8 is a bad request on Workers as well as Node, while BOM JSON stays accepted', async () => {
  const statement={bind(){return this;},async first(field){return field==='secret'?'test-salt':{hits:1};},async run(){}};
  const DB={prepare(){return statement;},async batch(){}};
  const send=bytes=>worker.fetch(new Request('https://worker.example/event',{
    method:'POST',headers:{Origin:'https://coolcode.ca','Content-Type':'application/json'},body:bytes}),{DB});
  const malformed=await send(new Uint8Array([0x7b,0xff,0x7d]));
  assert.equal(malformed.status,400);
  assert.equal((await malformed.json()).error,'Invalid JSON request.');
  const valid=new TextEncoder().encode('\ufeff'+JSON.stringify({tool:tools[0].id,type:'pageview'}));
  assert.equal((await send(valid)).status,204);
});

test('site event stores an approved label once per time scale and drops arbitrary inputs',async t=>{
  const id='8a5edab282632443', writes=[];
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    if (init.redirect!=='manual') throw new TypeError('Unsupported or unsafe redirect mode');
    assert.equal(url,'https://coolcode.ca/assets/site-page-ids.json');
    return Response.json([id]);
  });
  const DB={prepare(sql){return {bind(...args){this.args=args;return this;},
    async first(field){return field==='secret'?'salt':{hits:1};},sql};},
    async batch(rows){writes.push(...rows.filter(r=>/^INSERT INTO (counts|count_minutes)\(/.test(r.sql)));}};
  for(const [tool,page,expected] of [['site',id,id],['site','/private?name=abc',''],['site','ffffffffffffffff',''],
      ['site',undefined,''],[tools[0].id,id,'']]){
    writes.length=0;
    const response=await worker.fetch(new Request('https://worker.example/event',{
      method:'POST',headers:{Origin:'https://coolcode.ca','Content-Type':'text/plain'},
      body:JSON.stringify({type:'pageview',tool,page,experiment:'ignored',variant:'x'})}),{DB});
    assert.equal(response.status,204);
    assert.equal(writes.length,2);
    for(const row of writes)assert.deepEqual(row.args.slice(1),[tool,expected,'','pageview']);
  }
});

test('page registry checks the live event allowlist without a database or a test visit',async t=>{
  // Isolate the module cache and clock from the other event tests.
  const {default:service}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64')+'#page-registry');
  const id='8a5edab282632443';
  let now=1, calls=0;
  t.mock.method(Date,'now',()=>now);
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    assert.equal(url,'https://coolcode.ca/assets/site-page-ids.json');
    assert.equal(init.redirect,'manual');
    calls++;
    if(calls===1) return new Response(JSON.stringify([id]),{status:302,headers:{Location:'https://example.org/'}});
    if(calls===2) return Response.json([id]);
    return Response.json(['unapproved value']);
  });
  const check=async()=> (await service.fetch(new Request('https://worker.example/registry/pages'),{})).json();
  assert.deepEqual(await check(),{schema:'coolcode.page-registry.v1',page_ids:[],state:'unavailable',issue:'http_302'});
  now+=31000;
  assert.deepEqual(await check(),{schema:'coolcode.page-registry.v1',page_ids:[id],state:'ready',issue:null});
  now+=301000;
  assert.deepEqual(await check(),{schema:'coolcode.page-registry.v1',page_ids:[id],state:'stale',issue:'invalid_list'});
  assert.equal(calls,3);
});
