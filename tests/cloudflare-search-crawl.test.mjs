import test from 'node:test';
import assert from 'node:assert/strict';
import {advance,release,iso} from '../services/cloudflare-edge/history.mjs';
import {analytics,pack,unpack} from '../services/cloudflare-edge/collector.mjs';
import {publishSignals} from '../services/cloudflare-edge/signals.mjs';

const start=Date.parse('2026-12-26T00:00:00Z'),minute=60000;
const tag='Search Engine Crawler';
const dt=i=>iso(start+i*minute);
const env={ZONE:'example',ZONE_ANALYTICS_TOKEN:'test'};
function request(path,ua='Googlebot/2.1',code=200,at=0,n=1,category=tag,method='GET') {
  return {count:n,avg:{sampleInterval:2},sum:{edgeResponseBytes:42*n},dimensions:{
    datetimeMinute:dt(at),verifiedBotCategory:category,userAgent:ua,clientRequestPath:path,
    clientRequestHTTPMethodName:method,edgeResponseStatus:code,cacheStatus:'hit',clientCountryName:'CA'
  }};
}

test('search categories and program claims must coincide on the same request group',async()=>{
  const day=advance(null,start,start+minute,[
    request('/paygrid/','Googlebot/2.1',200,0,50,''),
    request('/paygrid/','Googlebot/2.1',200,0,31,'AI Crawler'),
    request('/paygrid/','Mozilla/5.0 (Linux Android) Mobile (compatible; Googlebot/2.1; +https://www.google.com/bot.html)',200,0,2),
    request('/paygrid/ec-05/','Mozilla/5.0 AppleWebKit/537.36 Chrome/130.0.0.0 (compatible; Googlebot/2.1)'),
    request('/paygrid/img.png','Googlebot-Image/1.0'),
    request('/paygrid/movie.mp4','Googlebot-Video/1.0'),
    request('/paygrid/','Googlebot-News'),
    request('/robots.txt','Google-InspectionTool/1.0'),
    request('/robots.txt','GoogleOther'),
    request('/sitemap.xml','Pretend/1.0 (+https://example.org/Googlebot)'),
    request('/sitemap.xml','Googlebot-Unrecognised/1.0'),
    request('/paygrid/','Applebot'),
    request('/paygrid/','bingbot'),
    request('/paygrid/','DuckDuckBot')
  ]);
  const data=day.searchCrawl;
  assert.equal(data.from,dt(0));assert.equal(data.until,dt(1));assert.equal(data.gapMs,0);
  assert.equal(data.sampled,true);
  const agents=Object.fromEntries(data.agents.map(a=>[a.family,a]));
  assert.deepEqual(agents.Googlebot.tools,[{tool:'paygrid',requests:3,bytes:126,front:2,frontOk:2,deep:1,
    deepOk:1,ok:3,phone:2,desktop:1,last:dt(0),lastFront:dt(0)}]);
  assert.equal(agents['Other search'].requests,4);
  assert.equal(agents['Googlebot media'].requests,3);
  for(const name of ['Bingbot','Applebot','DuckDuckGo'])assert.equal(agents[name].requests,1);
  assert.equal(day.requests,94);
  assert.deepEqual((await unpack(await pack(day))).searchCrawl,data);
  assert.doesNotMatch(JSON.stringify(publishSignals(day,release(day))),/searchCrawl|lastFront|frontOk|deepOk|Googlebot media|Other search/);
});

test('responses, resource groups and minute timestamps stay bounded and private',()=>{
  const bot='Googlebot/2.1 sensitive-agent';
  const snapshot=advance(null,start,start+60*minute,[
    request('/paygrid/?q=secret',bot,304,30),
    request('/paygrid/',bot,201,15),
    request('/paygrid/index.html',bot,204,36,1,tag,'HEAD'),
    request('/paygrid/private-record/',bot,200,23,2),
    request('/paygrid/other.html',bot,302,37),
    request('/robots.txt',bot,500,59),
    request('/sitemap-pages.xml',bot,429,58),
    request('/',bot,304,44),
    request('/paygrid/data.json',bot,403,39),
    request('/planetpapers/planets/private-planet',bot,404,35),
    request('/no-secret-user.css',bot,0,5)
  ]);
  const x=start+60*minute;
  const report=advance(snapshot,x,x+minute,[request('/paygrid/',bot,503,60)]);
  const [a]=report.searchCrawl.agents;
  assert.deepEqual(a.hours.map(h=>[h.hour,h.requests]),[[0,12],[1,1]]);
  assert.deepEqual(a.tools.map(t=>[t.tool,t.last,t.lastFront]),[
    ['paygrid',dt(60),dt(30)],['site',dt(59),undefined],['planetpapers',dt(35),undefined]]);
  assert.equal(a.frontOk,2);assert.equal(a.deepOk,2);
  assert.equal(a.phone,undefined);assert.equal(a.desktop,undefined);
  const surface=['home','front','deep','maps','robots','data','assets','other'];
  const statuses=['ok','unchanged','redirect','missing','rateLimited','client','server','otherStatus'];
  assert.deepEqual(surface.map(k=>a[k]),[1,4,3,1,1,1,1,1]);
  assert.deepEqual(statuses.map(k=>a[k]),[4,2,1,1,1,1,2,1]);
  const sum=(rows,f)=>rows.reduce((n,r)=>n+(r[f]??0),0);
  for(const field of [...surface,...statuses,'frontOk','deepOk','requests','bytes']){
    assert.equal(sum(a.hours,field),a[field]);assert.equal(sum(a.tools,field),a[field]);
  }
  assert.doesNotMatch(JSON.stringify(report.searchCrawl),/private|secret|sensitive|q=|\.css|\.html|\/paygrid|\/2\.1/);
});

test('a fallback, incomplete group or dropped minute cannot create a zero or a continuous interval',()=>{
  const lacking=request('/');delete lacking.dimensions.verifiedBotCategory;
  let day=advance(null,start,start+minute,[lacking]);
  assert.equal(day.searchCrawl,undefined);
  day=advance(day,start+minute,start+2*minute,[request('/','Googlebot',200,1,3,'')]);
  assert.deepEqual(day.searchCrawl,{from:dt(1),until:dt(2),gapMs:0,sampled:true,agents:[]});
  const missing=request('/','Googlebot',200,2);delete missing.dimensions.datetimeMinute;
  day=advance(day,start+2*minute,start+3*minute,[request('/','Googlebot',200,2),missing]);
  day=advance(day,start+3*minute,start+4*minute,[],true);
  assert.equal(day.searchCrawl.until,dt(2));
  day=advance(day,start+4*minute,start+5*minute,[request('/','Googlebot',200,4)]);
  assert.equal(day.searchCrawl.from,dt(1));assert.equal(day.searchCrawl.until,dt(5));
  assert.equal(day.searchCrawl.gapMs,2*minute);assert.equal(day.searchCrawl.agents[0].requests,1);
});

test('a successful empty rich query records coverage, a rejected category keeps the prior minute feed',async t=>{
  const queries=[];
  t.mock.method(globalThis,'fetch',async (_url,init)=>{
    const {query}=JSON.parse(init.body);queries.push(query);
    if(queries.length===2)return Response.json({errors:[{message:'unknown field verifiedBotCategory'}]});
    return Response.json({data:{viewer:{zones:[{httpRequestsAdaptiveGroups:[]}]}}});
  });
  const rich=await analytics(env,start,start+minute,true);
  const fallback=await analytics(env,start+minute,start+2*minute,true);
  assert.equal(queries.length,3);
  assert.match(queries[0],/verifiedBotCategory/);
  assert.doesNotMatch(queries[2],/verifiedBotCategory|clientIP|clientRequestQuery/);
  assert.match(queries[2],/datetimeMinute/);
  const day=advance(null,start,start+minute,rich);
  assert.deepEqual(day.searchCrawl,{from:dt(0),until:dt(1),gapMs:0,sampled:false,agents:[]});
  assert.equal(advance(day,start+minute,start+2*minute,fallback).searchCrawl.until,dt(1));
});
