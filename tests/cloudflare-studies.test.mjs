import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';
import {archiveStudies, publicStudies} from '../services/cloudflare-edge/studies.mjs';
import {airportIds} from '../services/cloudflare-edge/airport-order.mjs';
import {listedIds} from '../services/cloudflare-edge/airport-listed.mjs';
import {unpack} from '../services/cloudflare-edge/collector.mjs';
import {FIRST,DAY,dayOf,iso} from '../services/cloudflare-edge/history.mjs';

const schema=await readFile(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8');
const start=Date.parse(dayOf(Date.parse(FIRST))), minute=60000;
const weekly='2026-12-21';
const unlisted=airportIds.filter(id=>!listedIds.has(id));
function setup(t) {
  const sqlite=new DatabaseSync(':memory:');
  sqlite.exec(schema);
  t.after(()=>sqlite.close());
  const db={prepare(sql) {
    const st=sqlite.prepare(sql);
    return {bind(...args) {
      return {all:()=>({results:st.all(...args)}),first:()=>st.get(...args),run:()=>st.run(...args)};
    }};
  }};
  const m=new Map(), storage={get:k=>m.get(k),put:(k,v)=>m.set(k,v)};
  const tick=(now,read,edition=async()=>weekly,source=()=>[])=>archiveStudies(
    {ARCHIVE:db,ZONE_ANALYTICS_TOKEN:'synthetic'},storage,now,edition,read,source);
  const saved=(d=start)=>sqlite.prepare('SELECT * FROM edge_study_days WHERE day=?').get(dayOf(d));
  return {db,sqlite,tick,saved};
}
const row=(path,agent='Googlebot',at=start+12*60*minute,n=1,interval=1)=>({
  dimensions:{clientRequestPath:path,datetimeMinute:iso(at),userAgent:agent},count:n,avg:{sampleInterval:interval}});
const airports=(n,agent,ids=unlisted)=>ids.slice(0,n).map(id=>row('/flightweather/airports/'+id+'/',agent));
const cards=(group,backwards=false,same=false)=>Array.from({length:12},(_,i)=>row(
  '/crawl-study/'+group+'/'+String(i+1).padStart(2,'0')+(group==='json'?'.json':'/'),
  'SemrushBot/1.0',start+DAY+minute*(same?30:backwards?30-i:30+i)));

test('v1 airport reference, allowlisted names, private small cells, UTC hold and rolling public window',async t=>{
  const {db,tick,saved}=setup(t);
  assert.equal(unlisted.length,2880);
  assert.equal(new Set(airportIds).size,3369);
  const records=[...airports(11,'Googlebot/1.0 private'),
    ...airports(10,'KeenableBot',Array.from(listedIds)),...airports(8,'KeenableBot'),
    ...airports(9,'ShapBot'),...airports(11,'Browser https://example.org/MirendilBot'),
    ...airports(12,'CoolCodeCheck/1.0'),row('/other/private','MirendilBot'),
    row('/flightweather/airports/1234567890/','Googlebot'),row('/flightweather/airports/'+unlisted[0]+'/','Googlebot',start+721*minute,3,2)];
  let calls=0;
  await tick(start+DAY+11*minute,p=>{
    calls++;
    assert.equal(p.pattern,'/flightweather/airports/%');
    assert.equal(p.start,FIRST);
    return records;
  });
  await tick(start+DAY+12*minute,()=>assert.fail());
  assert.equal(calls,1);
  const privateDay=await unpack(saved().packed);
  assert.equal(Object.keys(privateDay.totals.ShapBot.unlisted).length,9);
  assert.doesNotMatch(JSON.stringify(privateDay),/private|Browser|https|airports\/|CoolCodeCheck|Mirendil/);
  assert.deepEqual((await publicStudies(db,start+2*DAY-1)).days,[]);
  const report=await publicStudies(db,start+2*DAY);
  assert.deepEqual(report.airport,{date:dayOf(start),listed:489,unlisted:2880});
  assert.deepEqual(report.days,[{day:dayOf(start),partial:true,sampled:true,edition:null,bots:[
    {family:'Googlebot',groups:{listed:{requests:0,distinct:0},unlisted:{requests:14,distinct:11}}},
    {family:'KeenableBot',groups:{listed:{requests:10,distinct:10}}}
  ]}]);
  assert.deepEqual((await publicStudies(db,start+62*DAY)).days,[]);
  assert.equal(saved().published,JSON.stringify(report.days[0]));
});

test('only a confirmed edition allows lab coverage, order excludes ties and small groups stay private',async t=>{
  const {db,tick,saved}=setup(t);
  const read=p=>p.pattern.startsWith('/crawl-study')?
    [...cards('forward'),...cards('reverse',true),...cards('json'),...cards('allowed').slice(0,4),
     ...cards('map').map(x=>({...x,dimensions:{...x.dimensions,userAgent:'ShapBot'}})),
     ...cards('reverse',false,true).map(x=>({...x,dimensions:{...x.dimensions,userAgent:'ShapBot'}})),
     ...['links/25/','links/04.json','json/05/','html/01/?private','other/01/'].map(x=>row('/crawl-study/'+x,'SemrushBot',start+DAY))]:[];
  for(let h=0;h<24;h+=4)await tick(start+DAY+h*60*minute,read);
  await tick(start+2*DAY+11*minute,read);
  const day=(await publicStudies(db,start+3*DAY)).days.at(-1);
  assert.equal(day.edition,weekly);
  assert.equal(day.partial,true); // the lab launch was partway through the UTC day
  const [a,b]=day.bots;
  assert.equal(a.family,'SemrushBot');
  assert.equal(a.groups.forward.order,100);
  assert.equal(a.groups.reverse.order,100);
  assert.equal(a.groups.json.distinct,12);
  assert.equal(a.groups.html.distinct,0);
  assert.equal(a.groups.allowed,undefined);
  assert.equal(a.groups.listed,undefined);
  assert.equal(b.groups.reverse.order,null);
  assert.doesNotMatch(JSON.stringify(await unpack(saved(start+DAY).packed)),/private|other/);
});

test('saturation splits, persists work across ticks and never publishes a truncated day',async t=>{
  const {db,tick,saved}=setup(t);
  let count=0;
  const intervals=[];
  const read=p=>{
    if(++count<=5)return Array(5000).fill(null);
    intervals.push([p.start,p.end]);
    return [];
  };
  const at=start+DAY+12*minute;
  await tick(at,read);
  assert.equal(saved().published,null);
  await tick(at+2*minute,read);
  assert.equal(saved().published,null);
  await tick(at+4*minute,read);
  assert.equal(intervals[0][0],FIRST);
  assert.equal(intervals.at(-1)[1],iso(start+DAY));
  for(let i=1;i<intervals.length;i++)assert.equal(intervals[i-1][1],intervals[i][0]);
  assert.deepEqual((await publicStudies(db,start+2*DAY)).days[0].bots,[]);
});

test('a missing manifest cannot invent lab zeros or block airport backfill and bad rows retry',async t=>{
  const {tick,saved}=setup(t);
  const at=start+DAY+20*minute;
  const unavailable=async()=>{throw Error('unavailable');};
  await assert.rejects(tick(at,()=>[row('/flightweather/airports/'+unlisted[0]+'/','Googlebot',start+DAY)],unavailable));
  assert.equal(saved(),undefined);
  await assert.rejects(tick(at+16*minute,()=>airports(12,'Googlebot'),unavailable));
  assert.equal(JSON.parse(saved().published).edition,null);
  assert.equal(JSON.parse(saved().published).bots[0].groups.forward,undefined);
});

test('edition requires the scoped live rule, marks changes and sends independent bounded queries',async t=>{
  let rule='',version=weekly;
  const calls=[];
  t.mock.method(globalThis,'fetch',async (url,opts)=>{
    assert.equal(opts.redirect,'manual');
    if(url.endsWith('edition.json'))return Response.json({version:1,recordsPerGroup:24,changing:version,stable:'2026-12-14'});
    if(url.endsWith('robots.txt'))return new Response(rule);
    const {query,variables}=JSON.parse(opts.body);
    if(!variables.pattern) {
      assert.match(query,/clientRequestPath_in/);
      return Response.json({data:{viewer:{zones:[{httpRequestsAdaptiveGroups:[]}]}}});
    }
    assert.match(query,/edgeResponseStatus:200/);
    assert.match(query,/clientRequestHTTPMethodName:"GET"/);
    calls.push(variables.pattern);
    return Response.json({data:{viewer:{zones:[{httpRequestsAdaptiveGroups:[]}]}}});
  });
  const at=start+DAY+20*minute;
  const env={ZONE_ANALYTICS_TOKEN:'synthetic',ARCHIVE:setup(t).db};
  const storage=new Map();
  const wake=()=>({get:k=>storage.get(k),put:(k,v)=>storage.set(k,v)});
  await assert.rejects(archiveStudies(env,wake(),at));
  assert.deepEqual(calls,['/flightweather/airports/%']);
  rule='User-agent: *\nAllow: /\nDisallow: /crawl-study/excluded/\nSitemap: https://coolcode.ca/sitemap.xml\n';
  await archiveStudies(env,wake(),at+15*minute);
  version='2026-12-14';
  await archiveStudies(env,wake(),at+260*minute);
  assert.equal((await env.ARCHIVE.prepare('SELECT changed FROM edge_study_editions').bind().first()).changed,1);
  await archiveStudies(env,wake(),at+DAY);
  assert.deepEqual(calls.slice(-2),['/flightweather/airports/%','/crawl-study/%']);
});

test('entry evidence survives privately, independently of the airport report',async t=>{
  const {db,tick,saved,sqlite}=setup(t);
  const at=start+DAY+12*minute;
  const hits=['/sitemap.xml','/flightweather/sitemap.xml','/private','/robots.txt'].map(path=>{
    const hit=row(path,'Googlebot contact hidden');
    Object.assign(hit.dimensions,{edgeResponseStatus:304,clientRequestHTTPMethodName:'GET'});
    return hit;
  });
  await assert.rejects(tick(at,()=>airports(10,'Googlebot'),undefined,()=>{throw Error('deferred');}));
  assert.ok(saved().published);
  await tick(at+16*minute,()=>assert.fail(),undefined,()=>hits);
  const data=await unpack(sqlite.prepare('SELECT packed FROM edge_study_sources WHERE finished=1').get().packed);
  assert.deepEqual(Object.keys(data.totals.Googlebot),['rootMap','airportMap','rules']);
  assert.equal(data.totals.Googlebot.airportMap.GET304[720],1);
  assert.doesNotMatch(JSON.stringify(data),/private|contact|hidden|sitemap.xml/);
  assert.doesNotMatch(JSON.stringify(await publicStudies(db,start+2*DAY)),/GET304|rootMap|airportMap|rules/);
});

test('a missed midday edition check stays partial and query sampling includes unrecognised agents',async t=>{
  const {tick,saved}=setup(t);
  const hour=60*minute;
  const read=p=>[row('/crawl-study/', 'Browser',Date.parse(p.start)+minute,3,2)];
  for(const offset of [1,2,3]){
    for(const h of [0,4,8,12,16,20]){
      if(offset===3 && h===12)continue;
      await tick(start+offset*DAY+h*hour,read);
    }
  }
  await tick(start+4*DAY+12*minute,read);
  const full=JSON.parse(saved(start+2*DAY).published);
  assert.equal(full.partial,false);
  assert.equal(full.sampled,true);
  const gap=JSON.parse(saved(start+3*DAY).published);
  assert.equal(gap.partial,true);
  assert.equal(gap.sampled,true);
  assert.deepEqual(gap.bots,[]);
});
