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
  return {DB,sql,SETLIST_FM_API_KEY:'fixture-token-only'};
}
const run=(env,payload,from=origin,method='POST')=>worker.fetch(new Request('https://worker.example/api/setlistatlas/search',{
  method,headers:{Origin:from,'Content-Type':'application/json'},body:method==='GET'?undefined:JSON.stringify(payload)
}),env);
function stub(t,fn){t.mock.method(globalThis,'fetch',fn);}
test('Concert search validates the origin and exact fields before spending quota',async t=>{
  const env=environment();
  let calls=0;
  stub(t,async()=>{calls++;return new Response(null,{status:400});});
  assert.equal((await run(env,{artistName:'Artist'},'https://example.org')).status,403);
  assert.equal((await run(env,{},origin,'GET')).status,405);
  for(const body of [{},{p:'1'},{p:'0',countryCode:'CA'},{artistName:'  '},{tourName:4},{url:'https://a.org'},{artistName:'Hi',x:'x'},
      {year:'2024',date:'12-12-2024'},{cityId:'123',cityName:'Anywhere'},{cityName:'a\nb'}]){
    assert.equal((await run(env,body)).status,400);
  }
  assert.equal((await run({},{cityName:'Lima'})).status,503);
  assert.equal(calls,0);
});
test('Concert searches retain attribution links, use a server header and never cache',async t=>{
  const env=environment(), query={artistName:'A & B',cityId:'11111',countryCode:'CA',p:'2'};
  const show={artist:{name:query.artistName},id:'sample',eventDate:'01-11-2024',url:'https://www.setlist.fm/setlist/example',venue:{name:'Hall'}};
  const data={page:2,total:21,itemsPerPage:20,setlist:[show]};
  let outgoing;
  stub(t,async(url,options)=>{outgoing={url:new URL(url),options};return Response.json(data);});
  const r=await run(env,query);
  assert.equal(r.status,200);
  assert.equal(outgoing.url.origin+outgoing.url.pathname,'https://api.setlist.fm/rest/1.0/search/setlists');
  assert.deepEqual(Object.fromEntries(outgoing.url.searchParams),query);
  assert.equal(outgoing.options.headers['x-api-key'],env.SETLIST_FM_API_KEY);
  assert.equal(outgoing.options.redirect,'manual');
  assert.equal(outgoing.options.cache,'no-store');
  assert.match(r.headers.get('Cache-Control'),/no-store/);
  const reply=await r.json();
  assert.deepEqual(reply.data,data);
  assert.ok(Number.isFinite(Date.parse(reply.fetched_at)));
  assert.equal((await run(env,query)).status,429);
  assert.equal(env.sql.prepare('SELECT COUNT(*) AS n FROM gateway_cache').get().n,0);
  const metadata=JSON.stringify(env.sql.prepare('SELECT * FROM gateway_budget').all());
  for(const value of [query.artistName,show.url,env.SETLIST_FM_API_KEY]) assert.equal(metadata.includes(value),false);
});
test('Concert errors do not relay credentials or source messages, including redirects',async t=>{
  for(const [status,expected] of [[302,502],[403,502],[404,200],[429,429],[200,502]]){
    const env=environment();
    stub(t,async()=>Response.json({details:env.SETLIST_FM_API_KEY},{status}));
    const r=await run(env,{venueName:'Example'});
    assert.equal(r.status,expected);
    const body=await r.text();
    assert.equal(body.includes(env.SETLIST_FM_API_KEY),false);
    if(status===404) assert.equal(JSON.parse(body).data.total,0);
  }
});
