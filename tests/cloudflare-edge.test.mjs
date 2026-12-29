import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';
import {advance,release,FIRST,DAY} from '../services/cloudflare-edge/history.mjs';
import {analytics,collect,observe,publicHistory,unpack,pack} from '../services/cloudflare-edge/collector.mjs';
import '../services/cloudflare-edge/test-labels.mjs';
import '../services/cloudflare-edge/test-sweeps.mjs';

const ms=Date.parse(FIRST);
const day=Date.parse('2026-12-25');
const script=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const visitor=(await import('data:text/javascript;base64,'+Buffer.from(script).toString('base64'))).default;
const schema=await readFile(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8');
function database(){
  const sqlite=new DatabaseSync(':memory:');
  sqlite.exec(schema);
  return {sqlite,prepare(q){
    const st=sqlite.prepare(q);let params=[];
    return {bind(...args){params=args;return this;},all(){return {results:st.all(...params)};},
      first(){return st.get(...params);},run(){return st.run(...params);}};
  },batch(seq){return seq.map(s=>s.run());}};
}
const row=(path,agent='ShapBot/1.0',status=404,n=1,method='GET')=>({
  count:n,dimensions:{clientRequestPath:path,userAgent:agent,edgeResponseStatus:status,
    clientRequestHTTPMethodName:method,cacheStatus:'hit',clientCountryName:'CA'},
  sum:{edgeResponseBytes:n*80},avg:{sampleInterval:1}});
const read=db=>db.sqlite.prepare('SELECT * FROM edge_days ORDER BY day DESC LIMIT 1').get();
const sqlRow={clientRequestPath:'/planetpapers/',userAgent:'Googlebot',edgeResponseStatus:200,
  sampleInterval:2,requests:'30',bytes:'3100'};
test('non-JS 404s and automation are independent of a filename list, with no raw request retained',async()=>{
  const path='/spectrumatlas/terrestrial-on.columns.gz';
  const r=advance(null,ms,ms+10000,[
    row('/planetpapers/secret-customer?x=sensitive','ShapBot/1.0 secret-UA',404,40),
    row('/anything/else','Mozilla/5.0',404,2),row('/abc/.env','curl/8.0'),
    row(path,'GPTBot',206,3),row(path,'Mozilla/5.0',200,1,'HEAD')
  ]);
  assert.equal(r.missing,43);
  assert.equal(r.requests,47);assert.equal(r.crawlers,44);assert.equal(r.large,4);
  assert.deepEqual(r.files[0].agents,[{family:'GPTBot',requests:3}]);
  assert.equal(r.files[0].gets,3);assert.equal(r.files[0].heads,1);assert.equal(r.files[0].partialGets,3);
  assert.equal(r.tools[0].missing,40);assert.equal(r.bots[0].tools[0].missing,40);
  assert.equal(r.errors.find(e=>e.kind==='config').requests,1);
  assert.doesNotMatch(JSON.stringify(r),/secret|sensitive|anything|\.env|Mozilla|curl|1\.0/);
  assert.deepEqual(await unpack(await pack(r)),r);
  assert.throws(()=>advance(r,ms,ms+20000,[]));
  assert.throws(()=>advance(null,ms,ms+20000,Array(10000).fill({})));
});
test('public projection suppresses rare labels, complements and user-requested tool names',()=>{
  const pub=release(advance(null,ms,ms+3000,[
    row('/planetpapers/', 'ShapBot',404,12),row('/','ShapBot',200,1),
    row('/robotwatch/','Googlebot',200,20),row('/','Bingbot',200,9),
    row('/planetpapers/', 'ChatGPT-User',200,27)
  ]));
  assert.equal(pub.bots.length,3);
  assert.equal(pub.bots.find(b=>b.family==='ShapBot').missing,null);
  assert.doesNotMatch(JSON.stringify(pub),/planetpapers|robotwatch|country|Browser|Bingbot/);
});
test('closed UTC publication waits 24h and omits the private payload',async()=>{
  const db=database();
  const summary={day:'2026-12-25',bots:[],partial:true,sampled:true};
  db.prepare('INSERT INTO edge_days(day,until_ms,limited,packed,published) VALUES(?,?,?,?,?)').bind(summary.day,day+DAY,0,'private',JSON.stringify(summary)).run();
  assert.deepEqual((await publicHistory(db,day+2*DAY-1)).days,[]);
  assert.deepEqual((await publicHistory(db,day+2*DAY)).days,[summary]);
});
test('limited mode resumes, then repairs the whole day without adding the same requests twice',async()=>{
  const db=database(), env={ARCHIVE:db}, now=day+440*60000;
  const source=async(_env,start,end,full)=>full?[row('/planetpapers/', 'Googlebot',200,30)]:[sqlRow];
  await collect(env,now,source);
  const limited=await unpack(read(db).packed);
  assert.equal(limited.limited,true);assert.equal(limited.sampled,true);assert.equal(limited.hits,null);
  assert.equal(limited.requests,30);assert.equal(limited.tools[0].missing,0);
  await collect(env,now,source);assert.equal(read(db).until_ms,day+432*60000);
  env.ZONE_ANALYTICS_TOKEN='test';
  await collect(env,now,source);
  const repaired=await unpack(read(db).packed);
  assert.equal(repaired.requests,30);assert.equal(repaired.hits,30);assert.equal(repaired.limited,false);
  const before=read(db);
  await collect(env,now,source);assert.deepEqual(read(db),before);
  await assert.rejects(collect(env,now+60000,async()=>{throw Error('offline');}));
  assert.deepEqual(read(db),before);
});
test('overlapping ticks and a full query page never duplicate or silently truncate traffic',async()=>{
  const db=database(),env={ARCHIVE:db},now=day+480*60000;
  const source=async(_env,start,end)=>end-start>150000?Array(5000).fill(sqlRow):[sqlRow];
  await Promise.all([collect(env,now,source),collect(env,now,source)]);
  assert.equal(read(db).until_ms,ms+150000);assert.equal((await unpack(read(db).packed)).requests,30);
});
test('edge reads require owner authorization, validate bounded UTC dates and never write browser counters',async t=>{
  const DB=database(),url='https://example.test/admin/edge?start=2026-12-25&end=';
  const get=(d,headers)=>visitor.fetch(new Request(url+d,{headers}),{DB});
  assert.equal((await get('2026-12-25',{})).status,401);
  const headers={Origin:'https://coolcode.ca',Authorization:'Bearer test-ephemeral'};
  t.mock.method(globalThis,'fetch',async()=>Response.json({id:911357}));
  for(const d of ['2026-12-24','2026-12-32','2027-03-28','']) assert.equal((await get(d,headers)).status,400);
  await collect({ARCHIVE:DB},day+440*60000,async()=>[sqlRow]);
  const res=await get('2026-12-25',headers);
  assert.equal(res.status,200);assert.equal(res.headers.get('Cache-Control'),'no-store');
  const {packed}=await res.json();
  assert.equal((await unpack(packed[0])).requests,30);
});
test('zone request goes only to the GraphQL endpoint and never follows a redirect',async t=>{
  const env={ZONE:'demo',ZONE_ANALYTICS_TOKEN:'  demo-credential\n'};
  let calls=0;
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    assert.equal(url,'https://api.cloudflare.com/client/v4/graphql');
    assert.equal(init.redirect,'manual');
    assert.equal(init.headers.Authorization,'Bearer demo-credential');
    const request=JSON.parse(init.body);
    assert.equal(request.variables.zone,'demo');
    assert.doesNotMatch(request.query,/clientIP|clientRequestQuery/i);
    if(calls++)return new Response('',{status:302});
    return Response.json({data:{viewer:{zones:[{httpRequestsAdaptiveGroups:[]}]}}});
  });
  assert.deepEqual(await analytics(env,ms,ms+1000,true),[]);
  await assert.rejects(analytics(env,ms,ms+1000,true),/http_302/);
  await assert.rejects(analytics({...env,ZONE_ANALYTICS_TOKEN:'bad\nheader'},ms,ms+1000,true),/format/);
  assert.equal(calls,2);
});

import {feeds,signalQuery,reduceSignal,publishSignals} from '../services/cloudflare-edge/signals.mjs';
const later=new Date(ms+3000).toISOString();
const categoryRow=(n,tag,agent='ShapBot secret')=>({
  count:n,avg:{sampleInterval:2},dimensions:{userAgent:agent,verifiedBotCategory:tag}});
const securityRow={clientRequestHTTPHost:'coolcode.ca',userAgent:'ShapBot secret',edgeResponseStatus:403,
  source:'bic',clientRefererHost:'account.example.co.uk',clientAsn:64500,clientRequestPath:'/planetpapers/private'};
test('secondary analytics queries avoid IPs and raw URLs, separate estimates from security event samples',()=>{
  for(const feed of feeds)assert.doesNotMatch(signalQuery(feed).query,/clientIP|QueryString|RequestURI|RefererPath/i);
  assert.match(signalQuery('responses').query,/edgeResponseStatus_geq:400,edgeResponseStatus_lt:600/);
  const v=reduceSignal('verification',null,FIRST,later,[categoryRow(23,'AI Search'),categoryRow(1,''),
    categoryRow(1,'not-reviewed','changed')]);
  assert.equal(v.requests,25);assert.ok(v.sampled);
  assert.deepEqual(v.categories.map(c=>c.category),['AI Search','Unclassified','Other verified']);
  const f=reduceSignal('firewall',null,FIRST,later,[...Array(3).fill(securityRow),
    {...securityRow,clientRefererHost:'secret.com'},{...securityRow,clientRequestHTTPHost:'unrelated.com'},
    {...securityRow,clientRefererHost:'192.0.2.1',source:'secret'},{...securityRow,clientRefererHost:''}]);
  assert.equal(f.events,6);assert.ok(f.sampled);assert.equal(f.networks[0].asn,64500);
  assert.equal(f.kinds[0].kind,'Browser Integrity Check');assert.equal(f.tools[0].events,6);
  assert.deepEqual(f.referrers,[{domain:'example.co.uk',events:3},{domain:'Other',events:2},{domain:'Unknown',events:1}]);
  const e=reduceSignal('responses',null,FIRST,later,[row('/.git/config'),row('/lost'),row('/','secret',503,22),row('/','',429)]);
  assert.equal(e.events,25);assert.deepEqual(e.kinds.map(k=>k.kind),['repository','page','server','client']);
  assert.doesNotMatch(JSON.stringify([e,v,f]),/\.git|lost|secret|changed|private|account|192\.0|not-reviewed/);
  assert.throws(()=>reduceSignal('responses',e,FIRST,later,[]));
  assert.throws(()=>reduceSignal('responses',null,FIRST,later,[row('/','',200)]));
});
test('public summaries withhold small counts, complements and all network and referrer information',()=>{
  const r=advance(null,ms,ms+3000,[row('/planetpapers/','ShapBot',404,21)]);
  r.verification=reduceSignal('verification',null,FIRST,later,[categoryRow(19,'AI Search'),categoryRow(2,'')]);
  r.firewall=reduceSignal('firewall',null,FIRST,later,[securityRow]);
  r.responses=reduceSignal('responses',null,FIRST,later,[row('/lost','ShapBot',404,19),row('/','',503,2)]);
  const packet=publishSignals(r,release(r));
  assert.deepEqual(packet.verification.byAgent,[]);
  assert.equal(packet.firewall.events,null);assert.deepEqual(packet.firewall.kinds,[]);
  assert.equal(packet.responses.events,21);assert.deepEqual(packet.responses.kinds,[]);
  assert.doesNotMatch(JSON.stringify(packet),/64500|example|referrers|networks|secret|403/);
  r.verification=reduceSignal('verification',null,FIRST,later,[categoryRow(21,'AI Search')]);
  assert.equal(publishSignals(r,release(r)).verification.byAgent[0].requests,21);
});
test('partial feed failure, saturation, retries and HTTP repairs preserve each independent cursor',async()=>{
  const db=database(),env={ARCHIVE:db,ZONE_ANALYTICS_TOKEN:'stub'},now=day+440*60000;
  await collect(env,now,async(_e,_a,_b,full)=>{if(full)throw Error();return [sqlRow];});
  const source=async(_e,feed,start,end)=>{
    if(feed==='verification')return [categoryRow(90,'AI Search')];
    if(feed==='firewall')throw Error('private');
    return end-start>150000?Array(5000).fill({}):[row('/lost')];
  };
  assert.equal(await observe(env,now,source),true);
  const a=await unpack(read(db).packed);
  assert.equal(a.verification.requests,90);assert.equal(a.responses.events,1);assert.ok(!a.firewall);
  assert.doesNotMatch(db.sqlite.prepare('SELECT status FROM edge_signal_state').get().status,/private/);
  await collect(env,now,async()=>[row('/','ShapBot',200,90)]);
  const repaired=await unpack(read(db).packed);
  assert.equal(repaired.limited,false);assert.deepEqual(repaired.verification,a.verification);
  const recovery=async(_e,feed)=>feed==='firewall'?[securityRow]:[row('/lost')];
  await Promise.all([observe(env,now,recovery),observe(env,now,recovery)]);
  const b=await unpack(read(db).packed);
  assert.equal(b.responses.events,2);assert.equal(b.firewall.events,1);
  assert.deepEqual(b.verification,a.verification);
  const previous=read(db);
  await observe(env,now,async()=>assert.fail('already caught up'));
  assert.deepEqual(read(db),previous);
});

const periodSource=await readFile(new URL('../services/cloudflare-visitor/edge-period.js',import.meta.url),'utf8');
const {edgePeriod}=await import('data:text/javascript;base64,'+
  Buffer.from(periodSource+'\nexport {edgePeriod}').toString('base64'));
const launchDay=day/60000;
const entries=db=>db.sqlite.prepare('SELECT total_changes() n').get().n;

test('a live schema upgrade preserves legacy hours and adds aligned comparisons without another write',async()=>{
  const db=database(), env={ARCHIVE:db,ZONE_ANALYTICS_TOKEN:'stub'};
  db.sqlite.exec('ALTER TABLE edge_days DROP COLUMN summary');
  const r=advance(null,ms,day+480*60000,[row('/robots.txt','ShapBot',200,30)]);
  advance(r,day+480*60000,day+506*60000,[row('/old','ShapBot',200,10)]);
  db.prepare('INSERT INTO edge_days VALUES(?,?,?,?,?)').bind(r.day,day+506*60000,0,await pack(r),null).run();
  const compare=(a,b)=>edgePeriod(db,launchDay+a,launchDay+b);
  assert.equal(await compare(0,516),null);
  db.sqlite.exec('ALTER TABLE edge_days ADD COLUMN summary TEXT');
  assert.equal(await compare(0,516),null);
  const before=entries(db);
  await collect(env,day+516*60000,async()=>[row('/new?private','private-agent',200,25)]);
  assert.equal(entries(db),before+1);
  const stored=read(db),s=JSON.parse(stored.summary);
  assert.deepEqual(s.cuts,[[480,30],[506,40],[508,65]]);
  assert.doesNotMatch(stored.summary,/new|private|ShapBot|agent|robots/);
  assert.doesNotMatch(JSON.stringify(release(await unpack(stored.packed))),/requestCuts|summary/);
  const expected={start:launchDay+480,end:launchDay+508,requests:35,sampled:false,limited:false};
  assert.deepEqual(await compare(0,516),expected);
  assert.deepEqual(await compare(481,516),{...expected,start:launchDay+506,requests:25});
  assert.deepEqual(await compare(480,507),{...expected,end:launchDay+506,requests:10});
  assert.equal(await compare(481,507),null); // No pair of full-minute cuts.
  assert.equal(await compare(508,516),null);
  assert.equal(entries(db),before+1); // All comparisons are read only.
});

function putPeriod(db,start,cuts,limited=0,sampled=false) {
  const date=new Date(start*60000).toISOString().slice(0,10);
  const [offset,requests]=cuts.at(-1),until=(start+offset)*60000;
  db.prepare('INSERT INTO edge_days(day,until_ms,limited,packed,summary) VALUES(?,?,?,?,?)')
    .bind(date,until,limited,'unneeded',JSON.stringify({until,requests,sampled,cuts})).run();
}
test('midnight, zero traffic, and a lagging end match exactly without retaining any private breakdown',async()=>{
  const db=database(),today=launchDay+1440;
  putPeriod(db,launchDay,[[480,20],[1435,210],[1440,222]]);
  putPeriod(db,today,[[2,10],[4,10],[6,15]],1,true);
  assert.deepEqual(await edgePeriod(db,today-5,today+14),
    {start:today-5,end:today+6,requests:27,sampled:true,limited:true});
  assert.deepEqual(await edgePeriod(db,today+2,today+5),
    {start:today+2,end:today+4,requests:0,sampled:true,limited:true});
  assert.deepEqual(await edgePeriod(db,today-5,today+1),
    {start:today-5,end:today,requests:12,sampled:false,limited:false});
  assert.deepEqual(await edgePeriod(db,today,today+7),
    {start:today,end:today+6,requests:15,sampled:true,limited:true});
  assert.equal(await edgePeriod(db,today,today),null);
  assert.equal(await edgePeriod(db,today-3.5,today),null);
});

test('a year of calendar totals uses scalar summaries for complete interior days and omits expired launch minutes',async()=>{
  const db=database(),start=launchDay+1440;
  putPeriod(db,launchDay,[[480,20],[1440,100]]);
  for(let i=0;i<365;i++)putPeriod(db,start+i*1440,[[2,1],[1440,10]],0,i===5);
  const before=entries(db);
  assert.deepEqual(await edgePeriod(db,launchDay,launchDay+4*1440),
    {start,end:launchDay+4*1440,requests:30,sampled:false,limited:false});
  assert.deepEqual(await edgePeriod(db,start,start+365*1440),
    {start,end:start+365*1440,requests:3650,sampled:true,limited:false});
  assert.equal(await edgePeriod(db,start,start+366*1440),null);
  assert.equal(entries(db),before);
});

test('gaps, stale metadata, decreasing totals and incomplete interior days never appear as complete',async()=>{
  const db=database(),start=launchDay+1440;
  putPeriod(db,start,[[1440,100]]);
  putPeriod(db,start+2880,[[1440,200]]);
  const compare=()=>edgePeriod(db,start,start+4320);
  assert.equal(await compare(),null);
  putPeriod(db,start+1440,[[1300,100]]);
  assert.equal(await compare(),null);
  db.sqlite.exec(`DELETE FROM edge_days WHERE day='2026-12-27'`);
  putPeriod(db,start+1440,[[1440,10]]);
  assert.equal((await compare()).requests,310);
  db.sqlite.exec(`UPDATE edge_days SET until_ms=until_ms-60000 WHERE day='2026-12-28'`);
  assert.equal(await compare(),null);
  db.sqlite.exec(`DELETE FROM edge_days WHERE day='2026-12-28'`);
  putPeriod(db,start+2880,[[120,80],[180,50],[1440,200]]);
  assert.equal(await compare(),null);
  db.sqlite.exec(`UPDATE edge_days SET summary='unreadable' WHERE day='2026-12-27'`);
  assert.equal(await compare(),null);
});

import {summarizeBrowser,refreshBrowser} from '../services/cloudflare-edge/browser.mjs';
test('summarizes source groups and independent daily browser timings only for reviewed public tool roots',async()=>{
  const requestPath='/carecompass/';
  const loads=['google.ca','www.google.ca','google.com','bing.com','not-google.ca','unknown.example','coolcode.ca','']
    .map(refererHost=>({n:1,requestPath,refererHost}));
  for(const path of ['/admin/','/carecompass/private/','/site/','/noticeguide/','/pwncheck-kanon/','/planetpapers/?private']) {
    loads.push({requestPath:path,refererHost:'google.ca',n:3});
  }
  const times=[{requestPath,n:7,lcp:1500000,inp:-1},{requestPath,n:3,lcp:2500000,inp:32000}];
  const summary=summarizeBrowser(FIRST,'2026-12-25T08:00:00.000Z',loads,times);
  assert.deepEqual(summary.tools,[{tool:'carecompass',views:8,samples:10,lcpMs:2500,inpMs:null,sources:[
    {source:'Google',count:3},{source:'Other external',count:3},{source:'Internal',count:1},{source:'Direct or missing',count:1}]}]);
  assert.doesNotMatch(JSON.stringify(summary),/unknown|bing|\.ca|private|1500000/);
  assert.throws(()=>summarizeBrowser(FIRST,FIRST,Array(5000).fill({}),[]));
  const env={ANALYTICS_SQL:{async query({query}){
    assert.doesNotMatch(query,/refererPath|address|clientIP|userAgent/i);
    return {data:query.includes('Pageload')?loads:times};
  }}};
  const capture=advance(null,ms,ms+30000,[row('/','Googlebot',200,25)]);
  await refreshBrowser(env,capture);
  assert.deepEqual(capture.browser.tools,summary.tools);
  assert.doesNotMatch(JSON.stringify(release(capture)),/browser|source|views|lcpMs|inpMs|carecompass|referer/i);
  capture.until='2026-12-25T09:00:00.000Z';
  await assert.rejects(refreshBrowser({ANALYTICS_SQL:{query:async()=>{throw Error('failed');}}},capture));
  assert.deepEqual(capture.browser.tools,summary.tools);
});
test('HTTP job coverage starts at deployment, suppresses small residuals and publishes only aggregate bytes',()=>{
  const a=advance(null,ms,ms+1000,[row('/','CoolCodeCheck/1.0 HeadlessChrome/159 (task)',200,50)]);
  delete a.checks;delete a.checksFrom;
  const b=advance(a,ms+1000,ms+2000,[row('/','CoolCodeCheck/1.0 HeadlessChrome/159 (task)',200,40),
    row('/','CoolCode catalogue dates/1.0',200,22),row('/','CoolCode delivery check/1.0',200,2)]);
  assert.equal(b.checksFrom,new Date(ms+1000).toISOString());
  assert.equal(b.checks[0].hits,40);
  const released=release(b);
  assert.equal(released.bots[0].bytes,114*80);
  assert.equal(released.checksPartial,true);
  assert.deepEqual(released.checks,[{job:'Browser tasks',requests:40,bytes:3200},{job:'Catalogue dates',requests:22,bytes:1760}]);
  assert.doesNotMatch(JSON.stringify(released),/Chrome|hits|checksFrom|Delivery checks/);
  const small=advance(null,ms,ms+1000,[row('/','CoolCode catalogue link audit/1.0',200,40),row('/','CoolCode delivery check/1.0',200,7)]);
  assert.deepEqual(release(small).checks,[]);
});

test('discovery only keeps fixed private labels, with coverage starting at upgrade',()=>{
  const before=advance(null,ms,ms+1000,[row('/','Googlebot',200,2)]);
  delete before.discovery;delete before.discoveryFrom;
  const day=advance(before,ms+1000,ms+2000,[
    row('/robots.txt','Googlebot',200,16),
    row('/planetpapers/sitemap.xml','Googlebot',200,20),
    row('/lakeprofiles/1122334455667788?foo=private','ShapBot',404,13),
    row('/planetpapers/planets/foobar-b','ShapBot',404,22),
    row('/planetpapers/records/foobar-b/','ShapBot',200,4),
    row('/planetpapers/','unknown UA with an address',200,5),
    row('/planetpapers/data/example.csv','CoolCodeCheck/1.0 (task)',200,8),
    row('/observatory/app.mjs','Googlebot',200,2)
  ]);
  assert.equal(day.discoveryFrom,new Date(ms+1000).toISOString());
  const next=advance(day,ms+2000,ms+3000,[row('/robots.txt','Googlebot',200,3)]);
  assert.equal(next.discovery.length,8);
  assert.equal(next.discovery.find(d=>d.label==='Crawler rules').requests,19);
  const total=k=>next.discovery.reduce((n,r)=>n+r[k],0);
  assert.equal(total('requests'),next.requests-2);
  assert.equal(total('missing'),35);
  assert.equal(total('bytes'),next.bytes-160);
  assert.equal(next.discovery.find(d=>d.label==='Tool front page').family,'No recognised name');
  assert.equal(next.discovery.find(d=>d.label==='Data file').family,'CoolCode checks');
  assert.equal(next.discovery.find(d=>d.label==='Short planet record address').missing,22);
  assert.equal(next.discovery.find(d=>d.label==='Short lake record address').missing,13);
  assert.doesNotMatch(JSON.stringify(next),/11223344|private|foobar|unknown UA|example\.csv/);
  assert.doesNotMatch(JSON.stringify(release(next)),/discovery|Site map|Short lake|Crawler rules/);
});

import {publicTrails} from '../services/cloudflare-edge/trails.mjs';
test('one closed-day companion records only releasable runs and cannot leak pending details', async()=>{
  const db=database(), env={ARCHIVE:db,ZONE_ANALYTICS_TOKEN:'stub'};
  const end=day+DAY,start=end-180000,now=end+480000;
  const name='MirendilBot', stamp='2026-12-25';
  const prev=advance(null,ms,day+8*3600000,[]);
  prev.until=new Date(start).toISOString();
  db.prepare('INSERT INTO edge_days(day,until_ms,limited,packed) VALUES (?,?,?,?)')
    .bind(stamp,start,0,await pack(prev)).run();
  db.prepare('INSERT INTO edge_trails(day,replay) VALUES(?,?)').bind(stamp,'tampered').run();
  const rows=Array.from({length:180},(_,i)=>{
    const r=row('/planetpapers/records/book-'+(i%150)+'/',name+' private text',200);
    r.dimensions.datetimeMinute=new Date(start+60000*Math.floor(i/60)).toISOString();
    return r;
  });
  await collect(env,now,async()=>rows);
  const saved=await unpack(read(db).packed);
  assert.equal(saved.sweepState.best.length,1);
  assert.equal(saved.sweepState.partial,true);
  assert.equal(saved.sweepState.active.length,0);
  assert.equal(db.prepare('SELECT replay FROM edge_trails').first().replay,'tampered');
  assert.deepEqual((await publicTrails(db,end+DAY-1)).days,[]);
  const released=(await publicTrails(db,end+DAY)).days[0];
  assert.equal(released.trails.runs[0].requests,180);
  assert.equal(released.trails.runs[0].family,name);
  assert.doesNotMatch(JSON.stringify(released),/tampered|book-|private text|sweepState|ages|pending|masks/);
  assert.equal((await publicHistory(db,end+DAY)).days[0].trails,undefined);
  assert.deepEqual((await publicTrails(db,end+DAY*62)).days,[]);
  const copy=structuredClone(released);
  delete copy.trails;
  copy.bots[0].tools=[];
  db.prepare('UPDATE edge_days SET published=?').bind(JSON.stringify(copy)).run();
  assert.deepEqual((await publicTrails(db,end+DAY)).days[0].trails.runs,[]);
});
test('a rejected minute dimension falls back to the original rich report', async t=>{
  let attempts=0;
  t.mock.method(globalThis,'fetch',async (_url,init)=>{
    const {query}=JSON.parse(init.body);
    if(!attempts++) {
      assert.match(query,/datetimeMinute/);
      return Response.json({errors:[{message:'unknown field datetimeMinute'}]});
    }
    assert.doesNotMatch(query,/datetimeMinute/);
    return Response.json({data:{viewer:{zones:[{httpRequestsAdaptiveGroups:[]}]}}});
  });
  assert.deepEqual(await analytics({ZONE:'test',ZONE_ANALYTICS_TOKEN:'stub'},ms,ms+60000,true),[]);
  assert.equal(attempts,2);
});

import {recoverBrowser} from '../services/cloudflare-edge/collector.mjs';

const minute=60000;
const rehearsal=async (db,start=day,finished=false)=>{
  const until=new Date(start+DAY).toISOString();
  const data={day:new Date(start).toISOString().slice(0,10),from:start===day?FIRST:new Date(start).toISOString(),until,
    browser:{until:finished?until:new Date(start+DAY-minute).toISOString(),tools:[]},requests:205,
    security:{events:100},searchCrawl:{sampled:true},requestCuts:[[1440,205]]};
  db.prepare('INSERT INTO edge_days(day,until_ms,limited,packed,summary,published) VALUES(?,?,?,?,?,?)')
    .bind(data.day,start+DAY,0,await pack(data),'unchanged','untouched').run();
  return data;
};
function clock(){
  const state=new Map();
  return {state,get:key=>state.get(key),put:(key,value)=>state.set(key,value)};
}

test('a failed browser close retries after rollover and never rewrites HTTP or the public projection',async t=>{
  const db=database(),storage=clock(),now=day+DAY+15*minute;
  t.after(()=>db.sqlite.close());
  const original=await rehearsal(db),before=read(db);
  let unavailable=true,queries=0;
  const env={ARCHIVE:db,ANALYTICS_SQL:{async query({query,params}) {
    queries++;
    assert.deepEqual(params,{start:FIRST,end:original.until});
    if(unavailable)throw Error('private response');
    return {data:query.includes('Pageload')?[{requestPath:'/carecompass/',refererHost:'private.example',n:2}]:[]};
  }}};
  await recoverBrowser(env,storage,now-1);
  assert.equal(queries,0);
  await assert.rejects(recoverBrowser(env,storage,now),/Closed browser summary deferred/);
  assert.deepEqual(read(db),before);
  assert.doesNotMatch(JSON.stringify([...storage.state]),/private|carecompass/);
  unavailable=false;
  await recoverBrowser(env,storage,now+59*minute);
  assert.equal(queries,2);
  await recoverBrowser(env,storage,now+60*minute);
  const after=read(db),record=await unpack(after.packed);
  assert.deepEqual({...after,packed:before.packed},{...before});
  assert.deepEqual({...record,browser:original.browser},original);
  assert.equal(record.browser.until,original.until);
  assert.deepEqual(record.browser.tools[0].sources,[{source:'Other external',count:2}]);
  assert.doesNotMatch(after.published+JSON.stringify(record),/private/);
  await recoverBrowser(env,clock(),now+80*minute);
  assert.equal(queries,4);
  assert.deepEqual(read(db),after);
});

test('closed recovery splits capped queries, combines provider groups and rejects unresolved saturation',async t=>{
  const db=database(),storage=clock(),now=day+DAY+15*minute;
  t.after(()=>db.sqlite.close());
  const original=await rehearsal(db),before=read(db);
  const requestPath='/carecompass/';
  let capped=true;
  const env={ARCHIVE:db,ANALYTICS_SQL:{async query({query,params}) {
    if(capped || params.start===FIRST && params.end===original.until)return {data:Array(5000).fill({})};
    return {data:query.includes('Pageload')?[{requestPath,refererHost:'google.com',n:2}]:
      [{requestPath,lcp:1550000,inp:150000,n:5}]};
  }}};
  await assert.rejects(recoverBrowser(env,storage,now),/deferred/);
  assert.deepEqual(read(db),before);
  capped=false;
  // Identical timing groups across both windows do not lift the privacy minimum.
  await recoverBrowser(env,storage,now+60*minute);
  const report=await unpack(read(db).packed);
  assert.deepEqual(report.browser.tools,[{tool:'carecompass',views:4,samples:10,
    sources:[{source:'Google',count:4}],lcpMs:null,inpMs:null}]);
});

test('closed recovery yields to a concurrent writer and skips sealed dates while catching up',async t=>{
  const db=database(),storage=clock(),now=day+2*DAY+15*minute;
  t.after(()=>db.sqlite.close());
  const first=await rehearsal(db),latest=await rehearsal(db,day+DAY,true);
  const packed=await pack({...first,security:{events:123}});
  let overlap=true,queries=0;
  const env={ARCHIVE:db,ANALYTICS_SQL:{async query() {
    queries++;
    if(overlap) {
      db.prepare('UPDATE edge_days SET packed=? WHERE day=?').bind(packed,first.day).run();
      overlap=false;
    }
    return {data:[]};
  }}};
  const get=async()=>unpack(db.prepare('SELECT packed FROM edge_days WHERE day=?').bind(first.day).first().packed);
  await recoverBrowser(env,storage,now);
  assert.equal(queries,0);
  await recoverBrowser(env,storage,now+10*minute);
  assert.equal((await get()).browser.until,first.browser.until);
  await recoverBrowser(env,storage,now+20*minute);
  const record=await get();
  assert.equal(record.security.events,123);
  assert.equal(record.browser.until,first.until);
  assert.deepEqual(record.browser.tools,[]);
  assert.deepEqual(await unpack(read(db).packed),latest);
});
