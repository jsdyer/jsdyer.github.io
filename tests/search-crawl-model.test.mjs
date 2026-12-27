import test from 'node:test';
import assert from 'node:assert/strict';
import {summarizeCrawls,legacyGoogle,inspectionGroups} from '../admin/search-crawl-model.mjs';
import {advance} from '../services/cloudflare-edge/history.mjs';

const day='2026-12-27',previous='2026-12-26',start=Date.parse(day),minute=60000;
const stamp=(day,time)=>day+'T'+time+':00.000Z';
const family='Googlebot',category='Search Engine Crawler';
function row(day,path,status=200,n=1,agent='Mobile Googlebot/2.1',tag=category) {
  return {count:n,sum:{edgeResponseBytes:n*15},avg:{sampleInterval:1},dimensions:{
    clientRequestHTTPMethodName:'GET',edgeResponseStatus:status,clientCountryName:'CA',cacheStatus:'miss',
    datetimeMinute:stamp(day,'00:00'),clientRequestPath:path,userAgent:agent,verifiedBotCategory:tag
  }};
}
function capture(day) {
  const rows=[
    row(day,'/paygrid/',304,2), row(day,'/paygrid/ec-05/',200,3),
    row(day,'/robots.txt',200,4,'Chrome/99 Googlebot/2.1'),
    row(day,'/sitemap.xml',429), row(day,'/paygrid/other/',404),
    row(day,'/paygrid/',200,6,'Googlebot-Image/1.0'),row(day,'/paygrid/',200,8,'bingbot/2.0'),
    row(day,'/paygrid/',200,100,'Googlebot/2.1','')
  ];
  rows[0].avg.sampleInterval=2;
  return advance(null,Date.parse(day),Date.parse(day)+minute,rows);
}
function history() {
  const from=stamp(previous,'00:00'),until=stamp(previous,'01:00');
  return {day:previous,from,until,sampled:false,
    bots:[{family,tools:[{tool:'paygrid',requests:15,missing:2}]},{family:'Bingbot',tools:[{tool:'other',requests:60,missing:6}]}],
    discoveryFrom:stamp(previous,'00:30'),discovery:[{family,label:'Site map',requests:4},{family:'Applebot',label:'Site map',requests:30}],
    verification:{from,until,sampled:true,byAgent:[
      {family,category,requests:7},{family,category:'Unclassified',requests:50},
      {family,category:'AI Search',requests:1},{family:'Bingbot',category,requests:12}
    ]}};
}

test('real collector projections keep Google web, media, other search and name-only observations separate',()=>{
  const a=capture(previous), b=capture(day);
  const original=JSON.stringify([a,b]);
  const s=summarizeCrawls([b,a]);
  assert.equal(s.totals.requests,22);
  assert.equal(s.totals.phone,14);
  assert.equal(s.totals.desktop,8);
  assert.equal(s.totals.frontOk,4);
  assert.equal(s.totals.deepOk,6);
  assert.equal(s.totals.unchanged,4);
  assert.equal(s.totals.missing,2);
  assert.equal(s.totals.rateLimited,2);
  assert.equal(s.totals.bytes,330);
  assert.equal(s.measuredMs,120000);
  assert.equal(s.first,a.from);
  assert.equal(s.until,b.until);
  assert.equal(s.sampled,true);
  assert.deepEqual(s.overview.map(r=>r.day),[previous,day]);
  assert.deepEqual(s.tools.map(t=>[t.tool,t.requests,t.days,t.frontDays,t.lastFront]),[
    ['paygrid',12,2,2,stamp(day,'00:00')],['site',10,2,0,null]
  ]);
  assert.equal(s.hours.length,24);
  assert.equal(s.hours[0].requests,22);
  assert.deepEqual(s.hours.filter(h=>h.available).map(h=>h.hour),[0]);
  assert.equal(summarizeCrawls([a],'Bingbot').totals.requests,8);
  assert.equal(summarizeCrawls([a],'Googlebot media').totals.requests,6);
  assert.equal(JSON.stringify([a,b]),original);
});

test('old Googlebot coverage stays separate, including its own window and sampling',()=>{
  const a=history(), s=summarizeCrawls([a]);
  assert.equal(s.first,null);
  assert.equal(s.until,null);
  assert.equal(s.measuredMs,0);
  assert.equal(s.sampled,false);
  const p=s.overview[0];
  assert.equal(p.available,false);
  assert.equal(p.requests,null);
  assert.equal(p.legacyClaimed,58);
  assert.equal(p.legacyVerified,7);
  assert.equal(p.legacySampled,true);
  assert.equal(p.legacyFrom,a.from);
  assert.equal(summarizeCrawls([a],'Bingbot').overview[0].legacyClaimed,null);
  assert.deepEqual(legacyGoogle([a]),{tools:[{tool:'paygrid',requests:15,missing:2}],
    surfaces:[{label:'Site map',requests:4}],from:a.from,until:a.until,
    discoveryFrom:a.discoveryFrom,discoveryUntil:a.until,sampled:false});
  const all=legacyGoogle([a,capture(day)]);
  assert.equal(all.tools.length,1);
  assert.equal(all.tools[0].requests,127);
  assert.equal(all.tools[0].missing,3);
  assert.equal(all.surfaces.find(r=>r.label==='Site map').requests,5);
  assert.equal(all.sampled,true);
});

test('gaps, empty intervals and measured zeroes remain different',()=>{
  const row={day,searchCrawl:{from:stamp(day,'00:30'),until:stamp(day,'03:15'),
    sampled:false,gapMs:minute*30,agents:[]}};
  const s=summarizeCrawls([{day:previous,gap:true},row]);
  assert.deepEqual(s.overview.map(r=>r.requests),[null,0]);
  assert.deepEqual(s.overview.map(r=>r.legacyClaimed),[null,null]);
  assert.equal(s.measuredMs,135*minute);
  assert.deepEqual(s.hours.filter(r=>r.available).map(h=>h.hour),[1,2]);
  assert.deepEqual(s.tools,[]);
  const measured=history();
  measured.verification.byAgent=[];
  assert.equal(summarizeCrawls([measured]).overview[0].legacyVerified,0);
});

test('latest observed requests can postdate the latest successful front page',()=>{
  const a=capture(previous);
  const b=advance(null,start,start+minute,[row(day,'/paygrid/data.json')]);
  b.searchCrawl.from=new Date(start+7000).toISOString();
  const s=summarizeCrawls([a,b]);
  assert.equal(s.measuredMs,113000);
  assert.equal(s.tools[0].frontDays,1);
  assert.equal(s.tools[0].days,2);
  assert.equal(s.tools[0].last,stamp(day,'00:00'));
  assert.equal(s.tools[0].lastFront,stamp(previous,'00:00'));
});

test('reject malformed snapshots, invalid counts, unexpected paths and duplicate buckets',()=>{
  const a=capture(day);
  assert.throws(()=>summarizeCrawls([a,a]));
  assert.throws(()=>summarizeCrawls([a],'google'));
  assert.throws(()=>summarizeCrawls([{day:'2027-02-29'}]));
  for(const change of [
    r=>r.agents.push(r.agents[0]), r=>r.agents[0].hours[0].hour=24,
    r=>r.agents[0].tools.push(r.agents[0].tools[0]),r=>r.agents[0].tools[0].tool='private/path',
    r=>r.agents[0].tools[0].last='invalid',r=>r.agents[0].tools[0].lastFront=r.until,
    r=>r.agents[0].tools[0].frontOk=0,r=>r.agents[0].hours[0].requests=-1,
    r=>r.agents[0].hours[0].desktop='1',r=>r.agents[0].requests=null,r=>r.gapMs=-3,
    r=>r.agents[0].bytes=Number.MAX_SAFE_INTEGER+1, r=>r.until=stamp(previous,'00:01')
  ]) {
    const copy=structuredClone(a);
    change(copy.searchCrawl);
    assert.throws(()=>summarizeCrawls([copy]));
  }
  const bad=history();
  bad.verification.byAgent.push(bad.verification.byAgent[0]);
  bad.bots[0].tools[0].missing=30;
  assert.throws(()=>summarizeCrawls([bad]));
  assert.throws(()=>legacyGoogle([bad]));
});

test('inspection groups separate checked URLs, exclusions and inventory by exact tool directory',()=>{
  const catalog=[{id:'paygrid',access:'browser'},{id:'pay',access:'browser'},{id:'download',access:'install'}];
  const main=['/paygrid/',true,day,'PASS','Submitted and indexed'];
  const groups=inspectionGroups([main,
    ['/paygrid/job/',true,day,'NEUTRAL','Discovered - currently not indexed'],
    ['/paygrid/old/',false,day,'NEUTRAL','Discovered - currently not indexed'],
    ['/paygrid/crawled/',true,day,'NEUTRAL','Crawled – currently not indexed'],
    ['/paygrid/pending/',true,null,null,null],
    ['/paygrid/new/',true,day,'NEUTRAL','URL is unknown to Google'],
    ['/paygrid/another/',true,day,'FAIL','Page with redirect'],
    ['/paygrid2/',true,day,'PASS'],['/download/',true,day,'PASS'],['/',true,day,'PASS'],
  ],catalog);
  assert.deepEqual([...groups.values()],[{tool:'paygrid',front:main,total:6,checked:5,indexed:1,
    discovered:1,crawled:1,unknown:1,other:1}]);
});
