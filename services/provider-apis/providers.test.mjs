// Run under Node 24. D1 SQL is exercised by SQLite, and fetch sees test fixtures only.
import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import mobility from './mobility.mjs';
import reference from './reference.mjs';

function database(t) {
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  class Statement {
    constructor(sql,args=[]) { this.sql=sql; this.args=args; }
    bind(...args){return new Statement(this.sql,args);}
    async first(col) {
      const row=db.prepare(this.sql).get(...this.args);
      return (col?row?.[col]:row) ?? null;
    }
    async all(){return {results:db.prepare(this.sql).all(...this.args)};}
    async run(){return db.prepare(this.sql).run(...this.args);}
  }
  return {
    db, prepare:sql=>new Statement(sql),
    batch:list=>Promise.all(list.map(item=>item.run()))
  };
}

const site='https://coolcode.ca';
const secret='TEST-CREDENTIAL-abcXYZ';
const ep='/api-health.json';
const tick='/figi?ticker=IBM&exchange=US&currency=USD';
const role='/skills?code=15-1254.00';
const game='/achievements?console=1';
const airport='/airports?airport=ARN';
const queues='/wait?airport=ARN';
const day=new Date().toISOString().slice(0,10);
const flight='/departures?airport=ARN&date='+day;
const stamp=day+'T12:05:00Z';
const aKey='SWEDAVIA_AIRPORTINFO_KEY';
const fKey='SWEDAVIA_FLIGHTINFO_KEY';
const wKey='SWEDAVIA_WAITTIME_KEY';
const mKey='OPENFIGI_API_KEY';
const oKey='ONET_API_KEY';
const rKey='RETROACHIEVEMENTS_API_KEY';
const sample={figi:'BBG000BLNNH6',name:'INTL BUSINESS MACHINES CORP',ticker:'IBM',exchCode:'US',compositeFIGI:'BBG000BLNNH6',securityType:'Common Stock',marketSector:'Equity',shareClassFIGI:'BBG001S5S399',securityType2:'Common Stock'};
const skills={start:1,end:1,total:1,element:[{id:'2.A.1.a',name:'Reading Comprehension',importance:75}]};
const titles=[{Title:'A Game',ID:3684,ConsoleID:1,NumAchievements:44,ImageIcon:'excluded'}];
const request=(path, init={})=>new Request('https://worker.example'+path,{headers:{Origin:site},...init});
async function call(worker,env,path,status=200,init) {
  const res=await worker.fetch(request(path,init),env);
  const text=await res.text();
  assert.equal(res.status,status,text.slice(0,100));
  assert.equal(res.headers.get('Access-Control-Allow-Origin'),site);
  assert.equal(res.headers.get('Cache-Control'),'no-store');
  assert.ok(!text.includes(secret));
  return JSON.parse(text);
}
async function health(worker,env,key) {
  const data=await call(worker,env,ep);
  assert.equal(data.length,worker===mobility?8:6);
  for(const r of data) assert.deepEqual(Object.keys(r),['key','status','checkedAt','lastSuccessAt']);
  return data.find(x=>x.key===key);
}
function context(t,...keys) {
  const calls=[];
  const env={API_BUDGET:database(t)};
  for (const k of keys) env[k]=secret;
  const http={calls,env,respond:()=>{throw Error('unexpected network request')}};
  t.mock.method(globalThis,'fetch',async(url,init)=>{
    calls.push({url:new URL(url),init});
    const res=http.respond(new URL(url),init);
    return res instanceof Response?res:Response.json(res);
  });
  return http;
}

test('committed Worker modules agree with their sources',()=>{
  execFileSync('python3',[fileURLToPath(new URL('./build.py',import.meta.url)),'--check']);
});

test('missing credentials produce visible status without provider calls, then turn pending on addition',async t=>{
  const {calls,env}=context(t);
  for (const [worker,key,path] of [[reference,rKey,game],[mobility,fKey,flight]]) {
    assert.deepEqual(await health(worker,env,key),{key,status:'missing',checkedAt:null,lastSuccessAt:null});
    assert.equal((await call(worker,env,path,503)).error.code,'missing');
    await worker.scheduled({},env);
    assert.equal((await health(worker,env,key)).status,'missing');
    env[key]=secret;
    assert.equal((await health(worker,env,key)).status,'pending');
  }
  assert.equal(calls.length,0);
});

test('health reads are passive, and scheduled checks retain failures, timestamps and recovery',async t=>{
  const client=context(t,mKey);
  client.respond=()=>[{data:[sample]}];
  const {env,calls}=client;
  await call(reference,env,tick);
  const ok=await health(reference,env,mKey);
  assert.equal(ok.status,'ok');
  assert.equal(ok.checkedAt,ok.lastSuccessAt);
  client.respond=()=>new Response(secret,{status:401});
  await reference.scheduled({},env);
  assert.equal(calls.length,2);
  assert.equal(calls[1].init.headers['X-OPENFIGI-APIKEY'],secret);
  const failed=await health(reference,env,mKey);
  assert.equal(failed.status,'rejected');
  assert.equal(failed.lastSuccessAt,ok.lastSuccessAt);
  await call(reference,env,tick);
  assert.deepEqual(await health(reference,env,mKey),failed);
  assert.equal(calls.length,2,'cache cannot mask the last rejection');
  client.respond=()=>[{data:[sample]}];
  await reference.scheduled({},env);
  assert.equal((await health(reference,env,mKey)).status,'ok');
  delete env[mKey];
  assert.equal((await health(reference,env,mKey)).status,'missing');
});

for (const [label,respond,code,status] of [
  ['redirect',()=>new Response(null,{status:302,headers:{Location:'https://example.com/'+secret}}),'upstream',502],
  ['provider denial',()=>new Response(secret,{status:403}),'rejected',502],
  ['rate cap',()=>new Response(secret,{status:429}),'quota',503],
  ['HTTP 200 key failure',()=>({message:'Invalid subscription key'}),'rejected',502],
  ['network failure',()=>{throw Error(secret)},'upstream',502],
  ['login HTML',()=>new Response('<html>login</html>'),'invalid',502],
  ['oversized response',()=>new Response('x'.repeat(1000001)),'invalid',502],
  ['missing data',()=>({}),'invalid',502],
  ['secret reflected in allowed field',()=>({...skills,element:[{...skills.element[0],name:secret}]}),'invalid',502]
]) test('fail closed on '+label,async t=>{
  const client=context(t,oKey);
  client.respond=respond;
  const out=await call(reference,client.env,role,status);
  assert.equal(out.error.code,code);
  const state=await health(reference,client.env,oKey);
  assert.equal(state.status,code);
  assert.ok(state.checkedAt && !state.lastSuccessAt);
  assert.equal(client.calls[0].init.redirect,'manual');
  assert.ok(!JSON.stringify(client.env.API_BUDGET.db.prepare('select * from provider_health').all()).includes(secret));
});

test('reject unsupported origins, methods, providers and ambiguous or oversized parameters',async t=>{
  const {env,calls}=context(t,rKey,oKey);
  await call(reference,env,tick,403,{headers:{Origin:'https://notcoolcode.ca'}});
  await call(reference,env,role,403,{headers:{}});
  await call(reference,env,ep,405,{method:'POST'});
  await call(reference,env,'/cron',404);
  for (const path of [ep+'?force=1',game+'&console=1','/achievements?console=999',role+'&url=evil',
    '/skills?code=15-1254.0','/figi?ticker=x&currency=EU','/figi?ticker=abc%0Adef','/figi?ticker='+('x'.repeat(200))]) {
    await call(reference,env,path,400);
  }
  for (const path of [flight+'&date=2026-01-02',airport+'1',queues+'&foo=1','/departures?airport=ARN&date=2002-07-04']) {
    await call(mobility,env,path,400);
  }
  assert.equal(calls.length,0);
});

test('atomic limits prevent excess upstream calls and local limits never mark a key invalid',async t=>{
  t.mock.method(Date,'now',()=>Date.parse('2026-12-10T10:01:00Z'));
  const client=context(t,mKey);
  client.respond=()=>[{data:[sample]}];
  const {env,calls}=client;
  const responses=await Promise.all(Array.from({length:15},(_,i)=>reference.fetch(request('/figi?ticker=B'+i),env)));
  assert.equal(responses.filter(x=>x.status===429).length,5);
  assert.equal(calls.length,10);
  assert.equal((await health(reference,env,mKey)).status,'ok');
  env.RATE_LIMITER={limit:async()=>({success:false})};
  await call(reference,env,tick,429);
  assert.equal(calls.length,10);
  await reference.scheduled({},env);
  assert.equal(calls.length,11);
});

test('a missing budget database never enables unrestricted requests',async t=>{
  const ctx=context(t);
  assert.equal((await call(reference,{},tick,503)).error.code,'unavailable');
  await call(reference,{},ep,503);
  assert.equal(ctx.calls.length,0);
});

test('mapping honours market and currency, caches normalized anonymous queries, marks truncation',async t=>{
  const ctx=context(t);
  ctx.respond=()=>[{data:Array(51).fill({...sample,extraneous:'omit'})}];
  const out=await call(reference,ctx.env,tick);
  assert.deepEqual(out.results[0],sample);
  assert.equal(out.results.length,50);
  assert.equal(out.truncated,true);
  const req=ctx.calls[0];
  assert.deepEqual(JSON.parse(req.init.body),[{idType:'TICKER',idValue:'IBM',exchCode:'US',currency:'USD'}]);
  assert.ok(!req.init.headers['X-OPENFIGI-APIKEY']);
  await call(reference,ctx.env,tick.toLowerCase());
  assert.equal(ctx.calls.length,1);
  assert.equal((await health(reference,ctx.env,mKey)).status,'missing');
  ctx.env[mKey]=secret;
  ctx.respond=()=>[{warning:'No identifier found.'}];
  assert.deepEqual((await call(reference,ctx.env,tick)).results,[]);
  assert.equal(ctx.calls.length,2);
});

test('skill values remain on original scale, with no missing values recoded to zero',async t=>{
  const ctx=context(t,oKey);
  ctx.respond=()=>({...skills,end:2,total:2,element:[skills.element[0],{id:'other',name:'No score'}]});
  const out=await call(reference,ctx.env,role);
  assert.deepEqual(out.results,skills.element);
  assert.equal(out.truncated,true);
  assert.equal(ctx.calls[0].init.headers['X-API-Key'],secret);
  ctx.respond=()=>new Response(secret,{status:422});
  await call(reference,ctx.env,'/skills?code=99-9999.00',400);
  assert.equal((await health(reference,ctx.env,oKey)).status,'ok');
});

test('RetroAchievements uses an allowlisted console, excludes hashes and caches reduced public fields',async t=>{
  const client=context(t,rKey);
  client.respond=()=>titles;
  const out=await call(reference,client.env,game);
  assert.deepEqual(out.results,[{id:3684,name:'A Game',count:44}]);
  assert.equal(client.calls[0].url.searchParams.get('f'),'1');
  assert.equal(client.calls[0].url.searchParams.get('h'),'0');
  assert.equal(client.calls[0].url.searchParams.get('y'),secret);
  await call(reference,client.env,game);
  assert.equal(client.calls.length,1);
  await reference.scheduled({},client.env);
  assert.equal(client.calls[1].url.searchParams.get('c'),'1');
  const saved=JSON.stringify(client.env.API_BUDGET.db.prepare('select * from provider_cache').all());
  assert.ok(!saved.includes(secret) && !saved.includes('ImageIcon'));
});

test('flight and airport products have independent statuses and validate station and UTC day',async t=>{
  const client=context(t,aKey,fKey);
  const row={FlightId:'SK007',DepartureTime:{ScheduledUtc:stamp,EstimatedUtc:null},ArrivalAirportEnglish:'Example',LocationAndStatus:{Terminal:'T5',Gate:'A1',FlightLegStatusEnglish:'Scheduled'}};
  client.respond=url=>url.pathname.startsWith('/airportinfo/') ? [{iata:'ARN',displayName:'Stockholm Arlanda Airport'}] :
    {From:{DepartureAirportIata:'ARN'},NumberOfFlights:1,Flights:[row]};
  const a=await call(mobility,client.env,airport);
  assert.deepEqual(a.results,[{code:'ARN',name:'Stockholm Arlanda Airport'}]);
  const b=await call(mobility,client.env,flight);
  assert.deepEqual(b.results,[{flight:'SK007',departure:new Date(stamp).toISOString(),projected:null,terminal:'T5',gate:'A1',status:'Scheduled',destination:'Example'}]);
  assert.equal(client.calls[0].init.headers['Ocp-Apim-Subscription-Key'],secret);
  assert.equal(client.calls[1].url.pathname,'/flightinfo/v2/ARN/departures/'+day);
  client.respond=()=>({From:{DepartureAirportIata:'GOT'},NumberOfFlights:1,Flights:[row]});
  await mobility.scheduled({},client.env);
  assert.equal((await health(mobility,client.env,fKey)).status,'invalid');
  assert.equal((await health(mobility,client.env,wKey)).status,'missing');
});

test('wait estimates never appear for stale, negative or overflowing readings',async t=>{
  const client=context(t,wKey);
  const row={queueName:'T5',currentTime:new Date().toISOString(),currentProjectedWaitTime:7,isFastTrack:false,overflow:false,terminal:'T5'};
  client.respond=()=>[row,{...row,overflow:true},{...row,currentProjectedWaitTime:-1},{...row,currentTime:'2020-01-01T01:01:11Z'}];
  const result=await call(mobility,client.env,queues);
  assert.deepEqual(result.results.map(r=>r.minutes),[7,null,null,null]);
});

test('a rejected OpenFIGI key never triggers an anonymous retry even with a cached anonymous result',async t=>{
  const ctx=context(t);
  ctx.respond=()=>[{data:[sample]}];
  await call(reference,ctx.env,tick);
  ctx.env[mKey]=secret;
  ctx.respond=()=>new Response(null,{status:401});
  await call(reference,ctx.env,tick,502);
  assert.equal(ctx.calls.length,2);
  assert.equal((await health(reference,ctx.env,mKey)).status,'rejected');
});

test('a long outage never discards last success, and only a subsequent valid check clears it',async t=>{
  const ctx=context(t,oKey);
  let now=Date.parse('2026-12-10T06:00:03Z');
  t.mock.method(Date,'now',()=>now);
  ctx.respond=()=>skills;
  await reference.scheduled({},ctx.env);
  const initial=await health(reference,ctx.env,oKey);
  ctx.respond=()=>new Response(null,{status:403});
  for (let i=1;i<=12;i++) {
    now+=6*3600*1000;
    await reference.scheduled({},ctx.env);
    const state=await health(reference,ctx.env,oKey);
    assert.equal(state.status,'rejected');
    assert.equal(state.lastSuccessAt,initial.checkedAt);
    assert.equal(state.checkedAt,new Date(now).toISOString());
  }
  now+=6*3600*1000;
  ctx.respond=()=>skills;
  await reference.scheduled({},ctx.env);
  const recovered=await health(reference,ctx.env,oKey);
  assert.equal(recovered.status,'ok');
  assert.equal(recovered.lastSuccessAt,new Date(now).toISOString());
});

test('the next UTC window can check fresh data after a missed or exhausted day',async t=>{
  const ctx=context(t,mKey);
  let now=Date.parse('2026-12-10T23:59:30Z');
  t.mock.method(Date,'now',()=>now);
  ctx.respond=()=>[{data:[sample]}];
  await call(reference,ctx.env,tick);
  ctx.env.API_BUDGET.db.prepare('UPDATE provider_budget SET hits=1200 WHERE id=?').run(mKey+':day');
  assert.equal((await call(reference,ctx.env,'/figi?ticker=BCE',429)).error.code,'limited');
  assert.equal(ctx.calls.length,1);
  now+=60_000;
  await call(reference,ctx.env,'/figi?ticker=BCE');
  assert.equal(ctx.calls.length,2);
});

const swissKey='SWISS_GTFS_RT_TOKEN';
function swissFixture(now, count=2) {
  const number=n=>n<128?[n]:[(n%128)|128,...number(Math.floor(n/128))];
  const str=s=>[...new TextEncoder().encode(s)];
  const msg=(id,val)=>[id*8+2,...number(val.length),...val];
  const header=msg(1,[...msg(1,str('2.0')),24,...number(Math.floor(now/1000)),...msg(4,str('20261217'))]);
  const rows=Array.from({length:count},(_,n)=>msg(2,[...msg(1,str('test-id-'+n)),
    ...msg(3,[...msg(1,[...msg(1,str('not-returned')),32,n?3:0]),...(n?[]:msg(2,[8,1]))])]));
  return new Uint8Array([...header,...rows.flat()]);
}
test('Swiss feed aggregates fields and strips auth on official redirects',async t=>{
  const c=context(t,swissKey);
  const now=Date.now();
  c.respond=url=>url.hostname==='api.opentransportdata.swiss'?
    Response.redirect('https://data.opentransportdata.swiss/feed.pb?signature=private',302):
    new Response(swissFixture(now));
  const out=await call(mobility,c.env,'/swiss');
  assert.deepEqual(out.results,[{issuedAt:new Date(Math.floor(now/1000)*1000).toISOString(),edition:'20261217',
    updates:2,withStops:1,cancelled:1}]);
  assert.equal(c.calls[0].init.headers.Authorization,'Bearer '+secret);
  assert.equal(c.calls[0].url.href,'https://api.opentransportdata.swiss/la/gtfs-rt');
  assert.ok(c.calls[1].init.headers['User-Agent']);
  assert.ok(!('Authorization' in c.calls[1].init.headers));
  for(const {init} of c.calls) assert.equal(init.redirect,'manual');
  assert.equal((await health(mobility,c.env,swissKey)).status,'ok');
  assert.deepEqual(await call(mobility,c.env,'/swiss'),out);
  await call(mobility,c.env,'/swiss?url=x',400);
  assert.equal(c.calls.length,2);
  await mobility.scheduled({},c.env);
  assert.equal(c.calls.length,2);
});
test('Swiss switches between time windows without allowing bursts, including scheduled checks',async t=>{
  const c=context(t,swissKey);
  let time=Date.parse('2026-12-19T04:01:59Z');
  t.mock.method(Date,'now',()=>time);
  c.respond=()=>new Response(swissFixture(time,0));
  await mobility.scheduled({},c.env);
  time+=1100;
  assert.equal((await call(mobility,c.env,'/swiss',429)).error.code,'limited');
  time+=30000;
  const out=await call(mobility,c.env,'/swiss');
  assert.equal(out.results[0].updates,0);
  time+=29500;
  assert.deepEqual(await call(mobility,c.env,'/swiss'),out);
  time+=1500;
  assert.notEqual((await call(mobility,c.env,'/swiss')).fetchedAt,out.fetchedAt);
  assert.equal(c.calls.length,3);
});
test('Swiss rejected, throttled, stale, malformed and wrong-host results leave safe diagnostics',async t=>{
  const now=Date.now();
  const bytes=swissFixture(now);
  for (const [response,status] of [[new Response('',{status:401}),'rejected'],
    [new Response('',{status:429}),'quota'],[new Response(swissFixture(now-360000)),'upstream'],
    [new Response(swissFixture(now+90000)),'upstream'],[new Response(bytes.slice(0,-1)),'invalid'],
    [new Response('not protobuf'),'invalid'],[Response.redirect('https://example.com/file'),'invalid']]){
    const c=context(t,swissKey);
    c.respond=()=>response;
    assert.equal((await call(mobility,c.env,'/swiss',status==='quota'?503:502)).error.code,status);
    assert.equal((await health(mobility,c.env,swissKey)).status,status);
    assert.equal(c.calls.length,1);
  }
});

const courtKey='CANLII_API_KEY', soundKey='FREESOUND_API_KEY', townKey='GEOAPIFY_API_KEY';
const soundWork={id:125,name:'Wave',duration:5.3,username:'Field scientist',
  license:'http://creativecommons.org/publicdomain/zero/1.0/',previews:{'preview-hq-mp3':'https://cdn.freesound.org/previews/0/125_72-hq.mp3'}};
const town={city:'Montréal',country_code:'ca',result_type:'city',state_code:'QC',lat:45.504321,lon:-73.57};
test('court directory takes no search text, keeps only publisher metadata and stores no rows',async t=>{
  const c=context(t,courtKey);
  c.respond=url=>{
    assert.equal(url.origin+url.pathname,'https://api.canlii.org/v1/caseBrowse/en/');
    assert.equal(url.searchParams.get('api_key'),secret);
    return {caseDatabases:[{name:'Court',jurisdiction:'on',databaseId:'onca',extra:secret}]};
  };
  await call(reference,c.env,'/courts?q=foo',400);
  const body=await call(reference,c.env,'/courts');
  assert.deepEqual(body.results,[{id:'onca',name:'Court',jurisdiction:'on'}]);
  assert.equal(c.env.API_BUDGET.db.prepare('SELECT COUNT(*) AS n FROM provider_cache').get().n,0);
  await call(reference,c.env,'/courts',429);
  assert.equal((await health(reference,c.env,courtKey)).status,'ok');
});
test('audio search has a CC0 filter, no arbitrary links, and no auth in the URL',async t=>{
  const c=context(t,soundKey);
  c.respond=(url,init)=>{
    assert.equal(url.origin+url.pathname,'https://freesound.org/apiv2/search/');
    assert.equal(url.searchParams.get('filter'),'license:"Creative Commons 0"');
    assert.equal(init.headers.Authorization,'Token '+secret);
    assert.ok(!url.href.includes(secret));
    return {count:3,next:secret,results:[soundWork,{...soundWork,id:489,previews:{'preview-lq-mp3':'https://example.com/other.mp3'}}]};
  };
  const res=await call(reference,c.env,'/sounds?q=wind');
  assert.equal(res.results[0].preview,soundWork.previews['preview-hq-mp3']);
  assert.equal(res.results[0].url,'https://freesound.org/people/Field%20scientist/sounds/125/');
  assert.equal(res.results[1].preview,null);
  assert.equal(res.truncated,true);
  c.respond=()=>({count:1,results:[{...soundWork,license:'https://creativecommons.org/licenses/by/4.0/'}]});
  await call(reference,c.env,'/sounds?q=harbour',502);
  assert.equal((await health(reference,c.env,soundKey)).status,'invalid');
});
test('town lookup limits results to Canadian cities, excludes addresses, caches rounded points',async t=>{
  const c=context(t,townKey);
  c.respond=url=>{
    assert.equal(url.searchParams.get('filter'),'countrycode:ca');
    assert.equal(url.searchParams.get('type'),'city');
    assert.equal(url.searchParams.get('text'),'Montréal');
    return {results:[{...town,address_line1:secret},{...town,result_type:'street'}]};
  };
  const a=await call(reference,c.env,'/places?q=Montre%CC%81al');
  assert.deepEqual(a.results,[{group:'qc',name:'Montréal, Quebec',lat:45.50432,lon:-73.57}]);
  await call(reference,c.env,'/places?q=Montr%C3%A9al');
  assert.equal(c.calls.length,1);
});
test('no unsupported parameters, cross-origin queries, email or street numbers sent',async t=>{
  const c=context(t,townKey,soundKey,courtKey);
  for (const path of ['/places?q=123+Main','/places?q=abc%40example.com','/sounds?q='+('a'.repeat(56)),'/sounds?q=bell&filter=anything','/places','/sounds?q=a&q=b','/courts?url=x'])
    await call(reference,c.env,path,400);
  for (const path of ['/places?q=Ottawa','/sounds?q=bell','/courts']) await call(reference,c.env,path,403,{headers:{}});
  assert.equal(c.calls.length,0);
});
test('all three new probes flag rejection, quota, outages and malformed responses',async t=>{
  for (const [status,expected] of [[403,'rejected'],[429,'quota'],[503,'upstream'],[200,'invalid']]){
    const c=context(t,townKey,soundKey,courtKey);
    c.respond=()=>Response.json({other:secret},{status});
    await reference.scheduled({},c.env);
    for(const key of [townKey,soundKey,courtKey])assert.equal((await health(reference,c.env,key)).status,expected);
    assert.equal(c.calls.length,3);
  }
});
