import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';

const source=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const origin='https://coolcode.ca';
function environment(){
  const sql=new DatabaseSync(':memory:');
  sql.exec('CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT); CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client));');
  const DB={prepare(query){return {args:[],bind(...args){this.args=args;return this;},async first(field){const row=sql.prepare(query).get(...this.args);return field?row?.[field]:row||null;},async all(){return {results:sql.prepare(query).all(...this.args)};},async run(){return sql.prepare(query).run(...this.args);}};},async batch(statements){sql.exec('BEGIN');try{const rows=[];for(const s of statements)rows.push(await s.all());sql.exec('COMMIT');return rows;}catch(e){sql.exec('ROLLBACK');throw e;}}};
  return {DB,sql,INGENIUM_API_TOKEN:'fixture-token-only'};
}
const run=(env,payload,from=origin,method='POST')=>worker.fetch(new Request('https://worker.example/api/signalrelics/ingenium',{
  method,headers:{Origin:from,'Content-Type':'application/json'},body:method==='GET'?undefined:JSON.stringify(payload)
}),env);
function stub(t,fn){t.mock.method(globalThis,'fetch',fn);}
test('Invalid requests never contact Ingenium; missing configuration is explicit',async t=>{
  const env=environment(); let calls=0;
  stub(t,async()=>{calls++;return new Response(null,{status:400});});
  assert.equal((await run(env,{query:'radio',page:1},'https://example.org')).status,403);
  assert.equal((await run(env,{},origin,'GET')).status,405);
  for(const body of [{},{query:'*',page:1},{query:'radio',page:11},{query:'radio',page:'1'},{query:'rad*',page:1},{query:' radios',page:1},{query:'radio',page:1,url:'https://example.com'}])
    assert.equal((await run(env,body)).status,400);
  assert.equal((await run({},{query:'radio',page:1})).status,503);
  assert.equal(calls,0);
});
test('Projected object metadata, attribution and no caching or query storage',async t=>{
  // A busy test runner may take longer than the full pacing interval.
  let clock=Date.UTC(2027,0,2,12);
  t.mock.method(Date,'now',()=>clock);
  const env=environment(), query={query:'radio receiver',page:2};
  const source={total:'25',offset:'20',limit:'20',docs:[{id:'2001.0307.002',objCatalogueNumber:'2001.0307',objName:'Receiver, radio',objManufacturer_Name:['Maker','Partner'],objModel:'Model A',objManufacturer_City:'Kitchener',objManufactured_DateFrom:1925,objManufactured_DateTo:1927,objManufactured_DateQualifier:'circa',docWebImage:'https://example.org/image',extra:'omit'}]};
  let outgoing;
  stub(t,async(url,options)=>{outgoing={url,options};return Response.json(source);});
  const r=await run(env,query);
  assert.equal(r.status,200);
  assert.equal(outgoing.url,'https://api.ingenium.ca/collection/v1/search');
  assert.equal(outgoing.options.headers.Authorization,'Bearer '+env.INGENIUM_API_TOKEN);
  assert.equal(outgoing.options.redirect,'manual');
  assert.equal(outgoing.options.cache,'no-store');
  const request=JSON.parse(outgoing.options.body);
  assert.equal(request.query,query.query);
  assert.equal(request.itemType,'obj');
  assert.equal(request.offset,20);
  assert.equal(request.limit,20);
  assert.ok(!request.fields.includes('objWebMedia'));
  assert.match(r.headers.get('Cache-Control'),/no-store/);
  const reply=await r.json();
  assert.equal(reply.data.total,25);
  assert.equal(reply.data.records[0].number,'2001.0307.002');
  assert.equal(reply.data.records[0].accession,'2001.0307');
  assert.equal(reply.data.records[0].url,'https://collections.ingenium.ca/en/id/2001.0307.002/');
  assert.equal(reply.data.records[0].maker,'Maker; Partner');
  assert.equal(reply.data.records[0].from,1925);
  assert.equal(reply.data.records[0].to,1927);
  assert.ok(!JSON.stringify(reply).includes('example.org'));
  assert.ok(!JSON.stringify(reply).includes(env.INGENIUM_API_TOKEN));
  clock+=999;
  assert.equal((await run(env,query)).status,429);
  clock+=1;
  assert.equal((await run(env,query)).status,200);
  assert.equal(env.sql.prepare('SELECT COUNT(*) AS n FROM gateway_cache').get().n,0);
  const metadata=JSON.stringify(env.sql.prepare('SELECT * FROM gateway_budget').all());
  for(const value of [query.query,source.docs[0].objCatalogueNumber,env.INGENIUM_API_TOKEN]) assert.equal(metadata.includes(value),false);
});
test('Handles empty responses, rejects bad responses and never relays source errors or credentials',async t=>{
  for(const [status,expected] of [[302,502],[403,502],[204,200],[429,429],[200,502]]){
    const env=environment();
    stub(t,async()=>status===204?new Response(null,{status}):Response.json({details:env.INGENIUM_API_TOKEN},{status}));
    const r=await run(env,{query:'radio',page:1});
    assert.equal(r.status,expected);
    const text=await r.text();
    assert.equal(text.includes(env.INGENIUM_API_TOKEN),false);
    if(status===204) assert.equal(JSON.parse(text).data.total,0);
  }
});

test('Never guess a part number from the shared artifact accession',async t=>{
  for(const id of [undefined,'1978.0163','../evil','obj_123']){
    const env=environment();
    stub(t,async()=>Response.json({total:1,offset:0,limit:20,docs:[{id,objCatalogueNumber:'1978.0163',objName:'Telephone'}]}));
    const r=await run(env,{query:'telephone',page:1});
    assert.equal(r.status,502);
    assert.equal((await r.json()).error.code,'invalid_source');
  }
});
