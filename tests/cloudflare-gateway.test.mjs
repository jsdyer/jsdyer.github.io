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
  return {DB,sql,PODCASTINDEX_API_KEY:'fake-public-test-key',PODCASTINDEX_API_SECRET:'fake-private-test-secret',YOUTUBE_API_KEY:'fake-youtube-secret',FDC_API_KEY:'fake-food-secret'};
}
const request=(path,headers={})=>new Request('https://worker.example'+path,{headers:{Origin:origin,...headers}});
const run=(path,env)=>worker.fetch(request(path),env);
function stub(t,fn){const original=globalThis.fetch;globalThis.fetch=fn;t.after(()=>{globalThis.fetch=original;});}

test('status exposes configuration booleans without database access or key values',async()=>{
  const r=await run('/api/status',{FDC_API_KEY:'never-show-this'}), body=await r.text();
  assert.equal(r.status,200);assert.equal(JSON.parse(body).configured.recipemath,true);assert.equal(body.includes('never-show-this'),false);
});

test('new credential status reports presence only and keyless adapters remain enabled',async()=>{
  const env={CANADAPOST_CLIENT_ID:'private-id',CANADAPOST_CLIENT_SECRET:'private-secret',ISED_CORPORATIONS_API_KEY:'private-ised'};
  const r=await run('/api/status',env), raw=await r.text(), status=JSON.parse(raw).configured;
  for(const name of ['parcelbench','corporateghosts','halifaxnext','inspectiontrail'])assert.equal(status[name],true,name);
  for(const secret of Object.values(env))assert.equal(raw.includes(secret),false);
  assert.equal((await(await run('/api/status',{CANADAPOST_CLIENT_ID:'only-one'})).json()).configured.parcelbench,false);
});

test('Halifax byte relay crosses the complete response wrapper with safe CORS headers',async t=>{
  const env=environment(), bytes=new Uint8Array([10,3,50,46,48]);
  const previous=globalThis.FixedLengthStream;globalThis.FixedLengthStream=class extends TransformStream {constructor(length){let size=0;super({transform(chunk,controller){size+=chunk.byteLength;if(size>length)throw new Error('Excess bytes');controller.enqueue(chunk)},flush(){if(size!==length)throw new Error('Short body')}})}};t.after(()=>{globalThis.FixedLengthStream=previous});
  stub(t,async()=>new Response(bytes,{headers:{'Content-Type':'application/protocol-buffer','Content-Length':String(bytes.length),'Set-Cookie':'never-forward=private'}}));
  const r=await run('/api/halifaxnext/realtime?feed=vehicles',env);
  assert.equal(r.status,200);assert.deepEqual(new Uint8Array(await r.arrayBuffer()),bytes);
  assert.equal(r.headers.get('Content-Type'),'application/x-protobuf');assert.equal(r.headers.get('Set-Cookie'),null);
  assert.equal(r.headers.get('Cache-Control'),'no-store');assert.equal(r.headers.get('Access-Control-Allow-Origin'),origin);
  assert.ok(r.headers.get('X-CoolCode-Fetched-At'));assert.match(r.headers.get('Access-Control-Expose-Headers'),/X-CoolCode-Fetched-At/);
});

test('federal detail dispatch is authenticated server-side and caches each corporation separately',async t=>{
  const env={...environment(),ISED_CORPORATIONS_API_KEY:'private-federal-key'};let calls=0;
  stub(t,async(target,options)=>{calls++;const u=new URL(target),id=u.pathname.split('/').at(-1);
    assert.equal(u.hostname,'apigateway-passerelledapi.ised-isde.canada.ca');assert.equal(options.headers.user_key,env.ISED_CORPORATIONS_API_KEY);
    return Response.json({corporationNumber:Number(id),corporateName:{legalName:'Corporation '+id},status:'active'});});
  assert.equal((await(await run('/api/corporateghosts/corporation?id=123',env)).json()).data.id,'123');
  assert.equal((await run('/api/corporateghosts/corporation?id=123',env)).status,200);assert.equal(calls,1);
  env.sql.prepare("DELETE FROM gateway_budget WHERE id='ised-corporations-lease'").run();
  assert.equal((await(await run('/api/corporateghosts/corporation?id=456',env)).json()).data.id,'456');assert.equal(calls,2);
  assert.equal(JSON.stringify(env.sql.prepare('SELECT * FROM gateway_cache').all()).includes(env.ISED_CORPORATIONS_API_KEY),false);
});

test('parcel rates pass through the complete handler without persisting quotes or postal inputs',async t=>{
  const env={...environment(),CANADAPOST_CLIENT_ID:'parcel-key',CANADAPOST_CLIENT_SECRET:'parcel-secret'};let quotes=0;
  // Advance a test clock by each requested delay. A real timer can wake just
  // before the SQL lease expires and cause a spurious 429 on the first quote.
  const start=Date.now(), calls=[], delays=[];
  let now=start;
  t.mock.method(Date,'now',()=>now);
  t.mock.method(globalThis,'setTimeout',(done,ms)=>{delays.push(ms);now+=ms;queueMicrotask(done);});
  stub(t,async(target,options)=>{
    calls.push(Date.now()-start);
    if(String(target).endsWith('/token'))return Response.json({token_type:'Bearer',access_token:'test-bearer',expires_in:3600});
    quotes++;assert.equal(options.headers.Authorization,'Bearer test-bearer');assert.equal(JSON.parse(options.body).quoteType,'counter');
    return Response.json([{serviceCode:'DOM.RP',serviceName:'Regular Parcel',priceDetails:{due:12+quotes,base:12}}]);});
  const path='/api/parcelbench/rates?origin=B3J1S9&destination=K1A0B1&weight=1&length=30&width=20&height=10&mailingDate='+new Date(start).toISOString().slice(0,10);
  const first=await run(path,env);assert.equal(first.status,200);assert.match(first.headers.get('Cache-Control'),/no-store/);assert.equal((await first.json()).data.quotes[0].total,13);
  const second=await run(path,env);assert.equal(second.status,200);
  assert.equal((await second.json()).data.quotes[0].total,14);assert.equal(quotes,2);
  assert.deepEqual(delays,[300,300]);
  assert.deepEqual(calls,[0,300,600]); // Token, first quote, second quote, with the real SQL lease intact.
  assert.equal(env.sql.prepare('SELECT COUNT(*) AS n FROM gateway_cache').get().n,0);
  const stored=JSON.stringify(env.sql.prepare('SELECT * FROM gateway_budget').all());
  for(const value of ['B3J1S9','K1A0B1','parcel-secret','test-bearer'])assert.equal(stored.includes(value),false);
});

test('invalid upstream UTF-8 is rejected and a leading BOM is decoded consistently',async t=>{
  const env=environment();let calls=0;
  stub(t,async()=>new Response(calls++===0?new Uint8Array([0xff]):'\ufeff{"foods":[]}'));
  const bad=await run('/api/recipemath/search?q=invalid',env);
  assert.equal(bad.status,502);assert.equal((await bad.json()).error.code,'source_encoding');
  const good=await run('/api/recipemath/search?q=valid',env);assert.deepEqual((await good.json()).data,{foods:[]});
});

test('missing runtime secrets, foreign origins and unsupported methods fail before upstream access',async t=>{
  stub(t,()=>{throw new Error('must not fetch');});
  assert.equal((await run('/api/podcastroute/search?q=space',{})).status,503);
  assert.equal((await worker.fetch(request('/api/status',{Origin:'https://elsewhere.example'}),{})).status,403);
  assert.equal((await worker.fetch(new Request('https://worker.example/api/status',{method:'POST'}),{})).status,405);
});

test('strict route and parameter validation reject disguised endpoints and duplicate keys',async t=>{
  const env=environment();stub(t,()=>{throw new Error('must not fetch');});
  for(const path of ['/api/podcastroute/anything/search?q=test','/api/recipemath/search?q=test&q=other','/api/channelqueue/videos?ids=not-valid','/api/distropilot/project?name=../admin']) assert.ok([400,404].includes((await run(path,env)).status),path);
});

test('Podcast Index signatures are correct and credentials are not cached or returned',async t=>{
  const env=environment();let calls=0;
  stub(t,async(url,options)=>{calls++;const u=new URL(url);assert.equal(u.hostname,'api.podcastindex.org');assert.equal(u.searchParams.get('q'),'astronomy');assert.equal(options.redirect,'manual');
    const h=options.headers;assert.equal(h.Authorization,createHash('sha1').update(env.PODCASTINDEX_API_KEY+env.PODCASTINDEX_API_SECRET+h['X-Auth-Date']).digest('hex'));
    return Response.json({status:'true',feeds:[{id:7,title:'Astronomy'}]});});
  const first=await(await run('/api/podcastroute/search?q=astronomy',env)).json();
  const second=await(await run('/api/podcastroute/search?q=astronomy',env)).json();
  assert.deepEqual(first.data,second.data);assert.equal(calls,2);assert.ok(first.fetched_at);
  assert.equal(env.sql.prepare('SELECT COUNT(*) AS n FROM gateway_cache').get().n,0);
  const cache=JSON.stringify(env.sql.prepare('SELECT * FROM gateway_cache').all());
  for(const secret of [env.PODCASTINDEX_API_KEY,env.PODCASTINDEX_API_SECRET])assert.equal(cache.includes(secret),false);
});

test('YouTube lookup preserves status and has a bounded explicit channel-search route',async t=>{
  const env=environment();let calls=0;
  stub(t,async url=>{calls++;const u=new URL(url);assert.equal(u.searchParams.get('key'),env.YOUTUBE_API_KEY);if(u.pathname.endsWith('/videos'))assert.equal(u.searchParams.get('part'),'snippet,contentDetails,status');else{assert.equal(u.searchParams.get('type'),'channel');assert.equal(u.searchParams.get('maxResults'),'10');}return Response.json({items:[{status:{madeForKids:true,embeddable:false}}]});});
  const r=await(await run('/api/channelqueue/videos?ids=abcdefghijk',env)).json();assert.equal(r.data.items[0].status.madeForKids,true);
  assert.equal((await run('/api/channelqueue/search?q=astronomy',env)).status,200);assert.equal(calls,2);
});

test('USDA pagination is bounded and source error bodies never expose credentials',async t=>{
  const env=environment();stub(t,async url=>{const u=new URL(url);assert.equal(u.searchParams.get('api_key'),env.FDC_API_KEY);assert.equal(u.searchParams.get('pageSize'),'20');return new Response('bad key '+env.FDC_API_KEY,{status:403});});
  const r=await run('/api/recipemath/search?q=oats&page=2',env);assert.equal(r.status,502);assert.equal((await r.text()).includes(env.FDC_API_KEY),false);
  assert.equal((await run('/api/recipemath/search?q=oats&page=999',env)).status,400);
});

test('credential-bearing upstream redirects are never followed',async t=>{
  const env=environment();let calls=0;stub(t,async()=>{calls++;return new Response(null,{status:302,headers:{Location:'https://evil.example/collect'}});});
  assert.equal((await run('/api/recipemath/food?id=123',env)).status,502);assert.equal(calls,1);
});

test('Repology strips unneeded fields and deduplicates records, retaining capture time',async t=>{
  const env=environment();stub(t,async()=>Response.json([{repo:'debian_13',version:'1.0',maintainers:['private@example.org']},{repo:'debian_13',version:'1.0'}]));
  const r=await(await run('/api/distropilot/project?name=sqlite',env)).json();assert.deepEqual(r.data,[{repo:'debian_13',version:'1.0'}]);assert.ok(r.fetched_at);
});

test('Repology uses an atomic sliding lease across requests, not a local counter',async t=>{
  const env=environment();let calls=0;stub(t,async()=>{calls++;return Response.json([{repo:'debian_13',version:'1'}]);});
  assert.equal((await run('/api/distropilot/project?name=one',env)).status,200);
  const r=await run('/api/distropilot/project?name=two',env);assert.equal(r.status,429);assert.equal(r.headers.get('Retry-After'),'2');assert.equal(calls,1);
  assert.equal(env.sql.prepare("SELECT hits FROM gateway_budget WHERE id LIKE 'repology:%'").get().hits,1,'locally rejected pacing must not consume a source call');
});

test('large normalized package evidence is cached and malformed package rows are rejected',async t=>{
  const env=environment();let calls=0;
  stub(t,async()=>{calls++;return Response.json(Array.from({length:320},(_,i)=>({repo:'distro'+i,version:'1',summary:'x'.repeat(1900)})));});
  assert.equal((await run('/api/distropilot/project?name=php',env)).status,200);
  assert.equal((await run('/api/distropilot/project?name=php',env)).status,200);assert.equal(calls,1);
  assert.ok(env.sql.prepare('SELECT length(payload) n FROM gateway_cache').get().n>500000);
  env.sql.prepare("DELETE FROM gateway_budget WHERE id='repology-lease'").run();
  globalThis.fetch=async()=>Response.json([{repo:'debian',version:null}]);
  assert.equal((await run('/api/distropilot/project?name=bad',env)).status,502);
});

test('global source budgets reject before any additional paid/quota request',async t=>{
  const env=environment();let calls=0;stub(t,async()=>{calls++;return Response.json({items:[]});});
  await run('/api/channelqueue/search?q=first',env);
  env.sql.prepare('UPDATE gateway_budget SET hits=50 WHERE id LIKE ?').run('youtube-search:%');
  const r=await run('/api/channelqueue/search?q=second',env);assert.equal(r.status,429);assert.ok(Number(r.headers.get('Retry-After'))>0);assert.equal(calls,1);
  assert.equal((await run('/api/channelqueue/search?q=first',env)).status,200);assert.equal(calls,1,'cached reads remain usable after quota reached');
});

test('only Repology gets a longer timeout; aborted sources have a distinct safe error',async t=>{
  const env=environment(), original=AbortSignal.timeout, times=[];
  AbortSignal.timeout=ms=>{times.push(ms);return AbortSignal.abort();};t.after(()=>{AbortSignal.timeout=original;});
  stub(t,async()=>{throw new Error('private URL and credential must not escape');});
  const r=await run('/api/distropilot/project?name=slow',env);assert.equal(r.status,504);assert.equal((await r.json()).error.code,'source_timeout');
  assert.equal((await run('/api/recipemath/food?id=123',env)).status,504);
  assert.deepEqual(times,[35000,12000]);
});

test('public RSS URL validation rejects local addresses, credentials and secret-bearing URLs',async t=>{
  const env=environment();stub(t,()=>{throw new Error('must not fetch');});
  for(const url of ['https://127.0.0.1/feed','https://[::1]/feed','https://user:pass@news.example.org/feed','https://localhost/feed','https://news.example.org:8443/feed','http://news.example.org/feed','https://news.example.org/feed?token=secret','https://abc.workers.dev/feed','https://api.coolcode.ca/feed'])assert.equal((await run('/api/feedharbour/feed?url='+encodeURIComponent(url),env)).status,400,url);
});

test('feeds validate every redirect and forward no cookies or caller authorization',async t=>{
  const env=environment();let calls=0;stub(t,async(url,options)=>{calls++;assert.equal(options.headers.Cookie,undefined);assert.equal(options.headers.Authorization,undefined);return new Response(null,{status:302,headers:{Location:'https://127.0.0.1/private'}});});
  const r=await worker.fetch(request('/api/feedharbour/feed?url=https%3A%2F%2Fnews.example.org%2Frss',{Cookie:'secret',Authorization:'Bearer secret'}),env);assert.equal(r.status,400);assert.equal(calls,1);
});

test('feeds return text in JSON, reject DTDs and HTML, and never execute markup',async t=>{
  const env=environment();const sources=['<!DOCTYPE rss SYSTEM "https://evil.example/xxe"><rss/>','<html>blocked</html>','<?xml version="1.0"?><rss version="2.0"><channel><title>News</title></channel></rss>'];
  stub(t,async()=>new Response(sources.shift()));
  assert.equal((await run('/api/feedharbour/feed?url=https%3A%2F%2Fnews.example.org%2Fone',env)).status,502);
  assert.equal((await run('/api/feedharbour/feed?url=https%3A%2F%2Fnews.example.org%2Ftwo',env)).status,502);
  const r=await run('/api/feedharbour/feed?url=https%3A%2F%2Fnews.example.org%2Fthree',env);assert.equal(r.status,200);assert.match(r.headers.get('Content-Type'),/application\/json/);assert.match((await r.json()).data.xml,/<rss/);
});

test('chunked oversize responses are cancelled and never cached',async t=>{
  const env=environment();let cancelled=false;
  stub(t,async()=>new Response(new ReadableStream({pull(c){c.enqueue(new Uint8Array(1_100_000));},cancel(){cancelled=true;}})));
  const r=await run('/api/recipemath/food?id=123',env);assert.equal(r.status,502);assert.equal(cancelled,true);assert.equal(env.sql.prepare('SELECT COUNT(*) AS n FROM gateway_cache').get().n,0);
});

test('cache is capped and expired records are evicted without touching visitor tables',async t=>{
  const env=environment();stub(t,async()=>Response.json({items:[]}));await run('/api/channelqueue/search?q=first',env);
  const insert=env.sql.prepare('INSERT INTO gateway_cache VALUES(?,?,?,?)');for(let i=0;i<260;i++)insert.run('record'+i,'{}',Date.now()+60000,i);
  await run('/api/channelqueue/search?q=second',env);assert.equal(env.sql.prepare('SELECT COUNT(*) AS n FROM gateway_cache').get().n,256);assert.equal(env.sql.prepare('SELECT COUNT(*) AS n FROM salts').get().n,1);
});

const newspaperPath='/api/newspapers/search?c=12&sp=1&st=gallery&dl=page&searchType=advanced&qs=halifax&ops=PHRASE&start_date=1800-01-01&end_date=1930-12-31&fo=json&at=results%2Cpagination';
const locEnvironment=()=>({...environment(),LOC_USER_AGENT:'test@example.org fake-lib-token'});
const newspaperPage={title:'Halifax in print',url:'https://www.loc.gov/resource/abc/1925-01-01/ed-1/',date:'1925-01-01'};
const locResponse=row=>({results:[row],pagination:{of:345,current:1,perpage:12,next:'official-page-2'}});

test('the actual Old News Halifax form reaches only the approved collection with its private header and caches safe fields',async t=>{
  const env=locEnvironment();let requests=0;
  stub(t,async(url,opts)=>{
    requests++;
    const target=new URL(url);
    assert.equal(target.origin,'https://www.loc.gov');
    assert.equal(target.pathname,'/collections/chronicling-america/');
    assert.equal(target.searchParams.get('qs'),'halifax');
    assert.equal(target.searchParams.get('end_date'),'1930-12-31');
    assert.equal(opts.redirect,'manual');
    assert.equal(opts.headers['User-Agent'],env.LOC_USER_AGENT);
    return Response.json({...locResponse({...newspaperPage,ignored:env.LOC_USER_AGENT}),request_headers:{ua:env.LOC_USER_AGENT}});
  });
  const first=await run(newspaperPath,env);
  const result=await first.text();
  assert.equal(first.status,200,result);
  assert.equal(JSON.parse(result).data.results[0].title,newspaperPage.title);
  assert.equal(result.includes('fake-lib-token'),false);
  assert.equal(await (await run(newspaperPath,env)).text(),result);
  assert.equal((await run(newspaperPath.replace('halifax','vancouver'),env)).status,429);
  assert.equal(requests,1);
});

const locHalifaxPageOne='https://www.loc.gov/collections/chronicling-america/?c=12&sp=1&st=gallery&dl=page&searchType=advanced&qs=halifax&ops=PHRASE&start_date=1800-01-01&end_date=1930-12-31&fo=json&at=results%2Cpagination';

// LOC reports the number of matching records as 'of' and the page count as
// 'total'. The scan and date are from the public Halifax curl response. Other
// scan numbers below are distinct fixture records, not live ranking claims.
function locHalifaxPage(page) {
  const first=(page-1)*12+1;
  const results=Array.from({length:12},(_,index)=>{
    const scan=first+index+1;
    return {date:'1917-12-07', title:`The Sun, December 7, 1917, image ${scan}`,
      url:`https://www.loc.gov/resource/sn83030431/1917-12-07/ed-1/?sp=${scan}`};
  });
  const pageUrl=n=>locHalifaxPageOne.replace('sp=1',`sp=${n}`);
  return {pagination:{current:page,perpage:12,of:407395,total:33950,from:first,to:first+11,
    results:`${first} - ${first+11}`,next:pageUrl(page+1),previous:page===1?null:pageUrl(page-1)},results};
}

test('LOC search sends the curl URL and headers, shares the canonical cache and preserves the next page',async t=>{
  const env=locEnvironment();
  const calls=[];
  stub(t,async(url,options)=>{
    calls.push({url:String(url),headers:[...new Headers(options.headers)],redirect:options.redirect});
    return Response.json(locHalifaxPage(calls.length));
  });
  const inbound=request(newspaperPath,{
    'User-Agent':'visitor browser',Accept:'text/html','Accept-Encoding':'br',
    Authorization:'Bearer visitor-only',Cookie:'visitor=only',Referer:'https://private.example/'
  });
  const first=await worker.fetch(inbound,env);
  assert.equal(first.status,200);
  assert.equal(first.headers.get('Access-Control-Allow-Origin'),origin);
  const firstData=(await first.json()).data;
  assert.equal(firstData.results.length,12);
  assert.deepEqual(firstData.results[0],locHalifaxPage(1).results[0]);
  assert.deepEqual(firstData.pagination,{of:407395,current:1,perpage:12,next:true});

  const reordered=new URL(inbound.url);
  reordered.searchParams.sort();
  const cached=await run(reordered.pathname+reordered.search,env);
  assert.equal(cached.status,200);
  assert.deepEqual((await cached.json()).data,firstData);
  assert.equal(calls.length,1);

  // Model a second search after the shared pacing window has elapsed.
  env.sql.prepare("UPDATE gateway_budget SET expiry=0 WHERE id='loc-newspapers-lease'").run();
  reordered.searchParams.set('sp','2');
  const second=await run(reordered.pathname+reordered.search,env);
  assert.equal(second.status,200);
  const secondData=(await second.json()).data;
  assert.deepEqual(secondData.pagination,{of:407395,current:2,perpage:12,next:true});
  assert.equal(secondData.results.length,12);
  assert.deepEqual(secondData.results[0],locHalifaxPage(2).results[0]);
  const firstUrls=new Set(firstData.results.map(row=>row.url));
  assert.ok(secondData.results.every(row=>!firstUrls.has(row.url)));
  assert.deepEqual(calls.map(call=>call.url),[locHalifaxPageOne,locHalifaxPageOne.replace('sp=1','sp=2')]);
  for(const call of calls){
    assert.equal(call.redirect,'manual');
    assert.deepEqual(call.headers,[['accept','*/*'],['accept-encoding','identity'],['user-agent',env.LOC_USER_AGENT]]);
  }
});

test('LOC reports the HTTP status without leaking the upstream error body or response headers',async t=>{
  const statuses=[403,404,503];
  const env=locEnvironment();
  let requests=0;
  stub(t,async()=>new Response('Private diagnostic: '+env.LOC_USER_AGENT,{
    status:statuses[requests++],
    headers:{'Content-Type':'text/html','Set-Cookie':'source-only=cookie','X-Private-Loc-Detail':env.LOC_USER_AGENT}
  }));
  for(const status of statuses){
    const response=await run(newspaperPath,env);
    assert.equal(response.status,status);
    assert.equal(response.headers.get('Access-Control-Allow-Origin'),origin);
    assert.equal(response.headers.get('Set-Cookie'),null);
    assert.equal(response.headers.get('X-Private-Loc-Detail'),null);
    const body=await response.text();
    assert.equal(JSON.parse(body).error.code,'loc_http_'+status);
    assert.doesNotMatch(body,/fake-lib-token|Private diagnostic|source-only/);
    env.sql.prepare("UPDATE gateway_budget SET expiry=0 WHERE id='loc-newspapers-lease'").run();
  }
  assert.equal(requests,statuses.length);
  assert.equal(env.sql.prepare('SELECT count(*) n FROM gateway_cache').get().n,0);
});

test('LOC temporary failures expose only validated retry guidance and remain recorded',async t=>{
  const env=locEnvironment(), date='Fri, 04 Dec 2026 13:20:00 GMT';
  let status, delay;
  stub(t,async()=>new Response('',{status,headers:{'Retry-After':delay}}));
  for(const [code,value,expected] of [[503,'60','60'],[504,date,date],[502,'0','0'],[503,'private-note',null],[403,'60',null]]){
    status=code;delay=value;
    const writes=[];
    const response=await worker.fetch(request(newspaperPath),env,{waitUntil:promise=>writes.push(promise)});
    await Promise.all(writes);
    assert.equal(response.status,status);
    assert.equal(response.headers.get('Retry-After'),expected);
    assert.match(response.headers.get('Access-Control-Expose-Headers'),/Retry-After/);
    assert.equal((await response.json()).error.code,'loc_http_'+status);
    env.sql.prepare("UPDATE gateway_budget SET expiry=0 WHERE id='loc-newspapers-lease'").run();
  }
  assert.equal(env.sql.prepare("SELECT sum(hits) n FROM api_outcomes WHERE code='loc_http_503'").get().n,2);
});

test('LOC distinguishes a connection failure from its request deadline and omits private transport details',async t=>{
  const env=locEnvironment();
  const timeout=AbortSignal.timeout;
  let expired=false;
  AbortSignal.timeout=ms=>expired?AbortSignal.abort():timeout(ms);
  t.after(()=>{AbortSignal.timeout=timeout;});
  stub(t,async()=>{throw new TypeError('Private URL '+env.LOC_USER_AGENT);});
  for(const [isTimeout,status,code] of [[false,502,'loc_connection'],[true,504,'loc_timeout']]){
    expired=isTimeout;
    const response=await run(newspaperPath,env);
    assert.equal(response.status,status);
    const body=await response.text();
    assert.equal(JSON.parse(body).error.code,code);
    assert.doesNotMatch(body,/fake-lib-token|Private URL/);
    env.sql.prepare("UPDATE gateway_budget SET expiry=0 WHERE id='loc-newspapers-lease'").run();
  }
  assert.equal(env.sql.prepare('SELECT count(*) n FROM gateway_cache').get().n,0);
});

test('newspaper searches reject redirects, HTML, oversized responses, credential echoes and unsupported query shapes',async t=>{
  const replies=[new Response(null,{status:302,headers:{Location:'https://untrusted.example/'}}),new Response('<html>',{headers:{'Content-Type':'text/html'}}),
    new Response('oversized',{headers:{'Content-Type':'application/json','Content-Length':'50000000'}}),Response.json(locResponse({...newspaperPage,title:'echo fake-lib-token'}))];
  stub(t,async(url)=>{assert.equal(new URL(url).hostname,'www.loc.gov');return replies.shift();});
  for(let n=0;n<4;n++){
    const r=await run(newspaperPath,locEnvironment());
    assert.equal(r.status,502);assert.equal((await r.text()).includes('fake-lib-token'),false);
  }
  for(const bad of ['&url=https://other.example/','&qs=again','&callback=foo']){
    assert.equal((await run(newspaperPath+bad,locEnvironment())).status,400);
  }
  assert.equal((await run(newspaperPath.replace('1800-01-01','1900-02-30'),locEnvironment())).status,400);
  assert.equal((await run(newspaperPath,environment())).status,503);
  assert.equal(replies.length,0);
});

test('an upstream newspaper rate limit pauses both apps; cached pages remain usable',async t=>{
  const env=locEnvironment();let requests=0;
  stub(t,async()=>++requests===1?Response.json(locResponse(newspaperPage)):new Response(null,{status:429}));
  assert.equal((await run(newspaperPath,env)).status,200);
  env.sql.prepare("DELETE FROM gateway_budget WHERE id='loc-newspapers-lease'").run();
  const other=newspaperPath.replace('halifax','other');
  const refused=await run(other,env);
  assert.equal(refused.status,429);assert.equal(refused.headers.get('Retry-After'),'3600');
  assert.equal((await run(other,env)).status,429);
  assert.equal((await run(newspaperPath,env)).status,200);assert.equal(requests,2);
});

test('the newspaper diagnostic uses its private configuration only for the exact POST route',async t=>{
  const env=locEnvironment();
  const sample={path:'/sample-receiver-check',target:'https://receiver.example/check'+new URL(newspaperPath,origin).search,
    userAgent:'sample receiver identity'};
  env.LOC_DIAGNOSTIC_CONFIG=JSON.stringify(sample);
  const calls=[];
  stub(t,async(url,options)=>{
    calls.push({url:new URL(url),headers:new Headers(options.headers),redirect:options.redirect});
    return new Response('discard this',{status:202,headers:{'X-Loc-Capture-Id':'sample-capture'}});
  });
  const send=(method,path)=>worker.fetch(new Request('https://worker.example'+path,{method}),env);
  await send('GET',sample.path);
  await send('POST',sample.path+'-elsewhere');
  assert.equal(calls.length,0);
  const response=await send('POST',sample.path+'?qs=ignored');
  const [call]=calls;
  assert.equal(call.url.origin+call.url.pathname,'https://receiver.example/check');
  assert.equal(call.url.searchParams.get('qs'),'halifax');
  assert.equal(call.headers.get('User-Agent'),sample.userAgent);
  assert.equal(call.redirect,'manual');
  assert.equal(response.headers.get('Cache-Control'),'no-store');
  assert.deepEqual(await response.json(),{receiver_status:202,capture_id:'sample-capture'});
});

const history='/api/govgrade/history', counts='/api/headlinevault/counts';
function chartRequest(path,input,env,site=origin) {
  return worker.fetch(new Request('https://worker.example'+path,{method:'POST',
    headers:{'Content-Type':'application/json','Origin':site},body:JSON.stringify(input)}),env);
}
test('chart routes refuse foreign origins, extra fields, URLs, raw operators and incomplete dates', async t=>{
  const env=environment();
  stub(t,()=>{throw Error('unexpected network')});
  const site={origin:'https://www.halifax.ca'};
  assert.equal((await chartRequest(history,site,env,'https://example.com')).status,403);
  assert.equal((await run(history,env)).status,405);
  assert.equal((await chartRequest(history,site,env)).status,503);
  assert.equal((await chartRequest(counts,{query:'river levels',mode:'all'},env)).status,503);
  for(const s of ['https://user@www.example.org','http://127.0.0.1','https://host.invalid','https://coolcode.ca/path']) {
    assert.equal((await chartRequest(history,{origin:s},env)).status,400);
  }
  assert.equal((await chartRequest(history,{...site,url:origin},env)).status,400);
  for(const q of [{query:'*'},{query:'source:ads'},{query:'   '},{end:'2099-01-01'},{cs:'other'}]){
    assert.equal((await chartRequest(counts,{query:'climate',mode:'any',...q},env)).status,400);
  }
  assert.equal((await chartRequest(counts,{query:'a'.repeat(1060)},env)).status,413);
  const pre=await worker.fetch(new Request('https://worker.example'+counts,{method:'OPTIONS',headers:{Origin:origin}}),env);
  assert.equal(pre.status,204);assert.match(pre.headers.get('Access-Control-Allow-Methods'),/POST/);
});
test('CrUX uses a fixed Google POST, omits missing p75s, caches only numeric history',async t=>{
  const env={...environment(),GOOGLE_WEB_PERF_API_KEY:'test-google-token'}, input={origin:'https://www.halifax.ca'};
  let calls=0,options,url;
  stub(t,async (u,init)=>{
    calls++;options=init;url=String(u);
    const d=day=>({year:2026,month:1,day});
    return Response.json({record:{key:{...input,formFactor:'PHONE'},metrics:{largest_contentful_paint:{percentilesTimeseries:{p75s:['2143','NaN']}}},
      collectionPeriods:[{firstDate:d(1),lastDate:d(28)},{firstDate:d(8),lastDate:{...d(4),month:2}}]},raw:'test-google-token'});
  });
  for(let i=0;i<2;i++){
    const r=await chartRequest(history,input,env);assert.equal(r.status,200);
    const txt=await r.text();assert.ok(!txt.includes('test-google-token'));
    assert.deepEqual(JSON.parse(txt).data,{...input,rows:[['2026-01-01','2026-01-28',2143]]});
  }
  assert.equal(calls,1);assert.equal(url,'https://chromeuxreport.googleapis.com/v1/records:queryHistoryRecord');
  assert.equal(new Headers(options.headers).get('x-goog-api-key'),'test-google-token');
  assert.equal(options.method,'POST');assert.equal(options.redirect,'manual');
  assert.equal(JSON.parse(options.body).formFactor,'PHONE');
  assert.doesNotMatch(JSON.stringify(env.sql.prepare('SELECT * FROM gateway_cache').all()),/halifax|test-google-token/);
});
test('Media Cloud returns 12 complete weeks, protects query text and paces cache misses',async t=>{
  const env={...environment(),MEDIA_CLOUD_API_KEY:'test-news-token'};
  const q={query:'river levels',mode:'all'};let calls=0,url,init;
  stub(t,async (u,i)=>{
    calls++;url=new URL(u);init=i;
    const start=Date.parse(url.searchParams.get('start'));
    return Response.json({count_over_time:{counts:Array.from({length:84},(_,n)=>({date:new Date(start+n*86400000).toISOString(),count:'3',total_count:20})).reverse()}});
  });
  for(let i=0;i<2;i++){
    const r=await chartRequest(counts,q,env);assert.equal(r.status,200);
    const txt=await r.text();assert.doesNotMatch(txt,/river|test-news-token/);
    const data=JSON.parse(txt).data;
    assert.equal(data.collection,34412234);assert.equal(data.rows.length,12);
    assert.deepEqual(data.rows[0],[url.searchParams.get('start'),21,140]);
  }
  assert.equal(url.hostname,'search.mediacloud.org');assert.equal(url.searchParams.get('q'),'"river" AND "levels"');
  assert.equal(new Headers(init.headers).get('authorization'),'Token test-news-token');
  const busy=await chartRequest(counts,{...q,query:'floods'},env);assert.equal(busy.status,429);
  assert.equal(calls,1);
  assert.doesNotMatch(JSON.stringify(env.sql.prepare('SELECT * FROM gateway_cache').all()),/river|test-news-token/);
});
test('Upstream redirects, secrets and incomplete weeks are never passed through',async t=>{
  const env={...environment(),MEDIA_CLOUD_API_KEY:'test-news-token',GOOGLE_WEB_PERF_API_KEY:'test-google-token'};
  stub(t,async (u,i)=>i.method==='GET'?Response.json({count_over_time:{counts:[]}}):
    new Response('test-google-token',{status:302,headers:{Location:'https://www.example.com'}}));
  for(const [path,input] of [[history,{origin:'https://www.halifax.ca'}],[counts,{query:'river levels',mode:'phrase'}]]){
    const r=await chartRequest(path,input,env);assert.equal(r.status,502);
    assert.doesNotMatch(await r.text(),/token|example.com|levels/);
  }
  assert.equal(env.sql.prepare('SELECT count(*) AS n FROM gateway_cache').get().n,0);
});

test('African water queries use fixed read-only services and no search cache',async t=>{
  const env=environment(),calls=[];
  const csv='date,area_wet_m2,percent_wet,area_dry_m2\n2020-04-01,25,25,75\n';
  stub(t,async(url,init)=>{
    const u=new URL(url);
    calls.push(u);
    assert.equal(init.redirect,'manual');
    assert.match(init.headers['User-Agent'],/CoolCode/);
    assert.deepEqual(Object.keys(init.headers).sort(),['Accept','User-Agent']);
    return u.hostname==='api.digitalearth.africa'?new Response(csv):Response.json({type:'FeatureCollection', features:[]});
  });
  for(const part of ['nearby?lat=-34.04&lon=19.205&reach=0.1&start=8','outline?uid=k3vwmjdbmc','observations?id=90561']){
    const r=await run('/api/radarscenes/'+part,env);
    assert.equal(r.status,200);
    const b=await r.json();
    assert.ok(b.fetched_at);
    if(part.startsWith('observations'))assert.equal(b.data,csv);
    else assert.deepEqual(b.data.features,[]);
  }
  assert.equal(calls[0].host,'geoserver.digitalearth.africa');
  assert.equal(calls[0].searchParams.get('bbox'),'19.105,-34.14,19.305,-33.94,EPSG:4326');
  assert.equal(calls[0].searchParams.get('startIndex'),'8');
  assert.equal(calls[1].searchParams.get('resourceID'),'DEAfrica_Waterbodies.k3vwmjdbmc');
  assert.equal(calls[2].pathname,'/waterbodies/waterbody/90561/observations/csv');
  assert.equal(env.sql.prepare('SELECT count(*) AS n FROM gateway_cache').get().n,0);
});
test('African water routes reject malformed fields before requests and validate data format',async t=>{
  const env=environment();let calls=0;
  stub(t,async()=>{calls++;return new Response('<html>Unexpected response</html>');});
  for(const part of ['observations?id=0','nearby?lat=-34&lon=18&reach=3','nearby?lat=34&lon=18&reach=1&start=5','outline?uid=k3vwmjdbmc&uid=k3vwmjdbmc','outline?uid=example','observations?id=1&url=test']){
    assert.equal((await run('/api/radarscenes/'+part,env)).status,400);
  }
  assert.equal(calls,0);
  assert.equal((await run('/api/radarscenes/observations?id=90561',env)).status,502);
});

const labelRequest=(env,barcode,originHeader=origin,extra={})=>worker.fetch(new Request('https://worker.example/api/labelcompare/check',{
  method:'POST',headers:{Origin:originHeader,'Content-Type':'application/json'},body:JSON.stringify({barcode,...extra})
}),env);
test('second label source validates GTIN and origin before sending one server-only request',async t=>{
  const env=environment(),code='08000500227848';
  let calls=0;
  stub(t,async(url,options)=>{
    calls++;
    assert.equal(String(url),'https://api.nutrigraphapi.com/v1/fetch?barcode='+code);
    assert.equal(options.headers['X-API-Key'],env.NUTRIGRAPH_API_KEY);
    assert.equal(options.redirect,'manual');
    return Response.json({gtin_barcode:code,data_source:'Label',usage:{private:'hidden'},analysed_data:{
      npiFoodPackagesAllergensIntolerances:{dairyQualified:'Yes',fishQualified:'No'},
      nutritionalInformation:{qualified:{backfillNutrientsProcessed:false}},
      generalData:{gtin14:code,productTitle:'A label',private:'hidden'},
      additionalInfo:{allergens:{Milk:true,Peanuts:false,Sugar:true},traces:'Check the wrapper'},
      ingredients:{stated:{ingredientList:[{text:'whey',allergens:{Milk:true},source:'Package'}]}}
    }});
  });
  assert.equal((await labelRequest(env,code)).status,503);
  env.NUTRIGRAPH_API_KEY='mock-test-credential';
  assert.equal((await labelRequest(env,code,'https://other.invalid')).status,403);
  assert.equal((await run('/api/labelcompare/check',env)).status,405);
  for(const wrong of ['00000000','123',8000500227848,code.slice(0,-1)+'9']) assert.equal((await labelRequest(env,wrong)).status,400);
  assert.equal((await labelRequest(env,code,origin,{store:'x'})).status,400);
  assert.equal(calls,0);
  const r=await labelRequest(env,code),s=await r.text();
  assert.equal(r.status,200);assert.match(r.headers.get('Cache-Control'),/no-store/);
  assert.equal(s.includes('hidden')||s.includes('mock-test-credential'),false);
  const {provenance,...fields}=JSON.parse(s).data;
  assert.deepEqual(fields,{barcode:code,title:'A label',flagged:['Milk'],qualified:['dairy'],evidence:[{ingredient:'whey',flags:['Milk'],source:'Package'}],traces:'Check the wrapper'});
  assert.deepEqual(Object.fromEntries(provenance.map(({key,value})=>[key,value])),
    {data_source:'Label',source:'Package',backfillNutrientsProcessed:false});
  assert.equal(env.sql.prepare('SELECT count(*) AS n FROM gateway_cache').get().n,0);
  assert.ok(!JSON.stringify(env.sql.prepare('SELECT * FROM gateway_budget').all()).includes(code));
  env.sql.exec("UPDATE gateway_budget SET hits=25 WHERE id LIKE 'label-check-day:%'");
  assert.equal((await labelRequest(env,code)).status,429);
  assert.equal(calls,1);
});

test('mismatched or unverified second label cannot replace the first',async t=>{
  const env={...environment(),NUTRIGRAPH_API_KEY:'mock-test-credential'};
  stub(t,async()=>Response.json({gtin_barcode:'8000500227848',analysed_data:{generalData:{gtin14:'12345678901231',productTitle:'Other'}}}));
  for(let i=0;i<3;i++) assert.equal((await labelRequest(env,'8000500227848')).status,502);
  assert.equal((await labelRequest(env,'8000500227848')).status,429);
});

test('label gateway refuses redirects without forwarding credentials or changing Worker compatibility',async t=>{
  const env={...environment(),NUTRIGRAPH_API_KEY:'test-secret'};
  let count=0;
  stub(t,async(url,options)=>{
    count++;
    assert.equal(options.redirect,'manual');
    return new Response('',{status:302,headers:{Location:'https://elsewhere.example/'}})
  });
  const r=await labelRequest(env,'8000500227848');
  assert.equal(r.status,502);
  assert.equal(count,1);
  assert.equal(r.headers.get('Location'),null);
});

test('Podcast Route refreshes saved references without persisting any provider response',async t=>{
  const env=environment(), hits=[];
  stub(t,async(url,options)=>{
    const u=new URL(url);
    assert.equal(options.cache,'no-store');
    hits.push(u.pathname);
    return Response.json({status:'true',description:'transient'},{headers:{'Cache-Control':'public, max-age=7200'}});
  });
  for(const query of ['episode?id=8','show?id=42','episodes?id=42','feed?url=https%3A%2F%2Fexample.org%2Fa.xml']){
    const res=await run('/api/podcastroute/'+query,env);
    assert.equal(res.status,200);
    assert.match(res.headers.get('Cache-Control'),/no-store/);
  }
  assert.deepEqual(hits.map(path=>path.split('/').slice(-2).join('/')),['episodes/byid','podcasts/byfeedid','episodes/byfeedid','podcasts/byfeedurl']);
  assert.equal(env.sql.prepare('SELECT COUNT(*) AS n FROM gateway_cache').get().n,0);
  for(const path of ['episode?id=-12','show?id=42&id=8','episode?id=8&url=bad']){
    assert.equal((await run('/api/podcastroute/'+path,env)).status,400);
  }
  assert.equal(hits.length,4);
});

test('an escaped package result exceeding the VPS packet limit bypasses only the cache',async t=>{
  const {apiHandle}=await import('data:text/javascript;base64,'+Buffer.from(source+'\nexport {apiHandle};').toString('base64'));
  const env={...environment(),STORAGE_MODE:'vps'};
  t.after(()=>env.sql.close());
  const rows=Array.from({length:215},(_,i)=>({repo:'repo'+i,version:'1',summary:'"'.repeat(1800)}));
  stub(t,async()=>Response.json(rows));
  const result=await apiHandle(request('/api/distropilot/project?name=php'),env,{});
  assert.deepEqual(result.body.data,rows);
  const payload=JSON.stringify(result.body);
  assert.ok(Buffer.byteLength(payload)<1000000 && Buffer.byteLength(JSON.stringify(payload))>1048576);
  assert.equal(env.sql.prepare('SELECT count(*) n FROM gateway_cache').get().n,0);
  assert.equal(env.sql.prepare("SELECT hits FROM gateway_budget WHERE id LIKE 'repology:%'").get().hits,1);
});
