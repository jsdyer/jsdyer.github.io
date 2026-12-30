import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {DAY,iso} from '../services/cloudflare-edge/history.mjs';
import {archiveOwner,capture,ingest,project,ownerSummary} from '../services/cloudflare-edge/behaviour.mjs';
import {archiveOwnerPatterns,archivePatterns,detect,ownerOnlyFamilies,publicPatterns} from '../services/cloudflare-edge/patterns.mjs';
import {identify} from '../services/cloudflare-edge/studies.mjs';
import {directories} from '../services/cloudflare-edge/directory-reference.mjs';
import {pack} from '../services/cloudflare-edge/collector.mjs';

const day='2027-01-10',start=Date.parse(day);
const fixture=()=>({version:2,day,partial:false,sampled:false,bots:{},additions:{},pending:[]});
const item=(ua,minute,path,n=1,method='GET',code=200)=>({
  dimensions:{datetimeMinute:iso(start+minute*60000),edgeResponseStatus:code,
    clientRequestPath:path,userAgent:ua,clientRequestHTTPMethodName:method},
  avg:{sampleInterval:1},sum:{edgeResponseBytes:13*n},count:n
});
const bot='Googlebot',other='Bingbot';
function run(items) {
  const rec=fixture();
  ingest(rec,items,start,start+DAY);
  return rec;
}
test('separate frozen province and sitemap denominators, including near misses',()=>{
  const paths=[...directories().get('lakeprofiles').paths.keys()];
  const mb=paths.slice(0,476).map(p=>item(bot,4,p));
  assert.equal(detect(run(mb.slice(1))).signals.length,0);
  const signal=detect(run(mb)).signals;
  assert.deepEqual(signal,[{kind:'boundary',family:bot,other:null,tool:'lakeprofiles',volume:476,metric:80}]);
  assert.equal(detect(run([...mb,...paths.slice(594,701).map(p=>item(bot,4,p))])).signals.length,0);
  const d=directories().get('flightweather');
  const listed=[...d.paths].filter(([,ix])=>d.listed.has(ix)).map(([path])=>item(other,1,path));
  const match=detect(run(listed));
  assert.equal(match.signals[0].kind,'sitemap');
  assert.equal(match.signals[0].metric,100);
  assert.equal(detect(run(listed.slice(0,440))).signals.length,0);
});

test('pace is measured in different rule-check minutes, retries and unrelated requests do not qualify',()=>{
  const regular=Array.from({length:10},(_,i)=>item(bot,i*45,'/robots.txt',2,i%2?'GET':'HEAD',304));
  const result=detect(run([...regular,item(bot,45,'/robots.txt',90),item(bot,200,'/robots.txt',71,'POST')]));
  assert.deepEqual(result.signals,[{kind:'rhythm',family:bot,other:null,tool:null,volume:10,metric:45}]);
  assert.deepEqual(detect(run(regular.slice(1))).signals,[]);
  assert.deepEqual(detect(run([0,31,44,48,60,90,142,222,225,353,354,500].map(t=>item(bot,t,'/robots.txt')))).signals,[]);
  const old=fixture();
  assert.equal(detect(old).partial,true);
  const supplement={day,until:start+600000,rules:{[bot]:Object.fromEntries(regular.map((r,i)=>[i*45,1]))},blocks:{}};
  assert.equal(detect(old,supplement).signals.length,1);
  assert.equal(detect(run([]),supplement).signals.length,0);
});

test('root and detail split requires the same quarter, distinct pages, successful GETs and different names',()=>{
  const rows=(agent,at,n=10)=>Array.from({length:n},(_,i)=>item(agent,at,'/planetpapers/records/private-route-'+i+'/',7));
  const root=item(bot,14,'/planetpapers/',80);
  const rec=run([root,...rows(other,14),item(other,14,'/planetpapers/data/events.json',900),
    item(bot,21,'/planetpapers/',150),...rows(other,21),
    item('Googlebot/1.0 with-private-text',22,'/unknown/path',1)]);
  const r=detect(rec);
  assert.deepEqual(r.signals,[{kind:'focus',family:other,other:null,tool:'planetpapers',volume:1040,metric:100},
    {kind:'split',family:bot,other,tool:'planetpapers',volume:220,metric:100}]);
  assert.doesNotMatch(JSON.stringify(rec),/private-route|with-private-text|unknown\/path/);
  assert.doesNotMatch(JSON.stringify([project(rec),ownerSummary(rec,null,start+DAY,start+DAY)]),/slots|blocks|patterns|rules/);
  for(const sample of [rows(other,15),rows(bot,14),rows(other,14,9),rows(other,14).map(x=>({...x,dimensions:{...x.dimensions,edgeResponseStatus:301}})),[item(other,14,'/planetpapers/records/single/',1000)]])
    assert.deepEqual(detect(run([root,...sample])).signals.map(s=>s.kind),sample.length===1?["focus"]:[]);
});

function setup(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(readFileSync(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8'));
  const db={prepare(q){const s=sql.prepare(q);return {bind(...p){return {
    all:()=>({results:s.all(...p)}),first:()=>s.get(...p),run:()=>s.run(...p)
  }}}}};
  const cache=new Map(),storage={get:k=>cache.get(k),put:(k,v)=>cache.set(k,v)};
  const owner=d=>JSON.parse(sql.prepare('SELECT summary FROM edge_pattern_private WHERE day=?').get(d).summary);
  return {sql,db,storage,owner};
}

test('sealing is required, repeats cannot overwrite history, two UTC boundaries and editorial pins are enforced',async t=>{
  const {sql,db,storage}=setup(t);
  const rec=run(Array.from({length:15},(_,i)=>item(other,i*15,'/robots.txt')));
  sql.prepare('INSERT INTO edge_behaviour_days VALUES(?,?,?,NULL)').run(day,start+DAY,await pack(rec));
  await archivePatterns(db,storage,start+DAY);
  assert.equal(sql.prepare('SELECT count(*) n FROM edge_pattern_days').get().n,0);
  sql.exec("UPDATE edge_behaviour_days SET published='{}'");
  await archivePatterns(db,storage,start+DAY+3600000);
  sql.exec("UPDATE edge_behaviour_days SET packed='invalid'");
  await archivePatterns(db,storage,start+2*DAY);
  sql.prepare('INSERT INTO edge_pattern_cases VALUES(?,?,?)').run('2026-12-26-perplexitybot','2026-12-26','{"unapproved":"secret"}');
  assert.deepEqual(await publicPatterns(db,start+2*DAY-1),{version:1,days:[],cases:[]});
  assert.deepEqual(await publicPatterns(db,start+2*DAY),{version:1,days:[detect(rec)],cases:[]});
  assert.equal((await publicPatterns(db,start+62*DAY)).days.length,0);
  assert.equal(sql.prepare('SELECT count(*) n FROM edge_pattern_days').get().n,1);
});

test('owner sees new, lapsed and returning matches at each checkpoint and retains them after closing',async t=>{
  const {sql,db,storage,owner}=setup(t);
  const at=m=>start+m*60000;
  const calls=[];
  const collect=async (m,items)=>{
    const now=at(m+8);
    await archiveOwner({ZONE_ANALYTICS_TOKEN:'test',ARCHIVE:db},storage,now,params=>{
      calls.push(params);
      return items;
    });
    await archiveOwnerPatterns(db,now);
    return owner(day);
  };
  const split=(minute,volume)=>[item(bot,minute,'/planetpapers/',volume),
    ...Array.from({length:10},(_,i)=>item(other,minute,'/planetpapers/records/test-'+i+'/',5))];
  const first=await collect(4,split(1,70));
  const hit={kind:'split',family:bot,other,tool:'planetpapers',volume:120,metric:100,
    active:true,firstSeen:at(4),lastSeen:at(4)};
  assert.deepEqual(first,{day,captured:at(12),through:at(4),closed:false,partial:true,sampled:false,signals:[hit]});
  const before=sql.prepare('SELECT total_changes() n').get().n;
  await archiveOwnerPatterns(db,at(14));
  assert.equal(sql.prepare('SELECT total_changes() n').get().n,before);
  assert.deepEqual((await collect(8,[])).signals,[{...hit,lastSeen:at(8)}]);
  const fade=minute=>item(other,minute,'/planetpapers/',150);
  assert.deepEqual((await collect(12,[fade(11)])).signals,[{...hit,lastSeen:at(8),active:false}]);
  const revived={...hit,volume:150,lastSeen:at(16)};
  assert.deepEqual((await collect(16,split(15,100))).signals,[revived]);
  assert.equal(calls.length,4);
  assert.equal(sql.prepare('SELECT count(*) n FROM edge_pattern_days').get().n,0);
  assert.deepEqual(await publicPatterns(db,start+3*DAY),{version:1,days:[],cases:[]});
  await capture(db,day,start+DAY+60000,()=>[fade(17)]);
  await archiveOwnerPatterns(db,start+DAY+60000);
  const end=owner(day);
  assert.deepEqual(end,{day,captured:start+DAY+60000,through:start+DAY,closed:true,
    partial:false,sampled:false,signals:[{...revived,active:false}]});
  assert.doesNotMatch(JSON.stringify(end),/test-|slots|blocks|packed|rules/);
  await archivePatterns(db,storage,start+DAY+60000);
  assert.deepEqual((await publicPatterns(db,start+2*DAY)).days,[{day,sampled:false,partial:false,signals:[]}]);
  await archiveOwnerPatterns(db,start+91*DAY);
  assert.deepEqual(owner(day),end);
});

test('owner backfill uses disjoint launch evidence and retries without another traffic query',async t=>{
  const {sql,db,owner}=setup(t);
  const now=start+DAY+8*3600000;
  const next='2027-01-11';
  const seed=d=>JSON.stringify({day:d,until:Date.parse(d)+6*3600000,blocks:{},
    rules:{[bot]:Object.fromEntries(Array.from({length:10},(_,i)=>[30*i,1]))}});
  for(const d of [day,next]) {
    const until=Date.parse(d)+(d===day?DAY:7*3600000);
    const record={...fixture(),day:d,sampled:true};
    // A legacy sealed checkpoint only has the published column as its boundary.
    if(d===next) {
      record.through=until;
      record.patterns={since:until-60000,rules:{},blocks:{}};
    }
    sql.prepare('INSERT INTO edge_pattern_days(day,supplement) VALUES(?,?)').run(d,seed(d));
    sql.prepare('INSERT INTO edge_behaviour_days VALUES(?,?,?,?)')
      .run(d,now,await pack(record),d===day?'{}':null);
  }
  sql.exec("CREATE TRIGGER fail BEFORE INSERT ON edge_pattern_private BEGIN SELECT RAISE(FAIL,'offline'); END");
  await assert.rejects(archiveOwnerPatterns(db,now),/offline/);
  sql.exec('DROP TRIGGER fail');
  await archiveOwnerPatterns(db,now+60000);
  for(const d of [day,next]) {
    const row=owner(d);
    assert.equal(row.captured,now);
    assert.equal(row.closed,d===day);
    assert.equal(row.sampled,true);
    assert.equal(row.partial,true);
    assert.deepEqual(row.signals,[{kind:'rhythm',family:bot,other:null,tool:null,volume:10,metric:30,
      active:true,firstSeen:row.through,lastSeen:row.through}]);
  }
  assert.deepEqual((await publicPatterns(db,now+3*DAY)).days,[]);
});

test('owner labels are exact, URL-free and separate from the existing public studies',()=>{
  const record=run(ownerOnlyFamilies.map(name=>item(
    'Mozilla/5.0 (compatible; '+name.toLowerCase()+'/1.0; +https://example.test/Googlebot)',1,'/robots.txt',19)));
  assert.equal(ownerOnlyFamilies.length,16);
  assert.deepEqual(Object.keys(record.bots),ownerOnlyFamilies);
  for(const family of ownerOnlyFamilies) {
    assert.equal(identify(family+'/1.0'),undefined);
    assert.equal(record.bots[family].requests,19);
  }
  assert.equal(ownerSummary(record,null,start+DAY,start+DAY).bots.length,ownerOnlyFamilies.length);
  assert.deepEqual(project(record).bots,[]);
  const mixed=run(['DuckAssistBot/1.0','DuckDuckBot','Googlebot/2.1 ExaSearchBot',
    'Baiduspider-render-test','prefix-Petalbot','ChatGPT-User-Suffix','CoolCodeCheck/1.0 (YouBot)',
    'Chrome https://example.test/AhrefsBot','GoogleOther.com','FooYouBot','X'.repeat(1024)+' SofyaBot']
    .map(x=>item(x,1,'/robots.txt',10)));
  assert.deepEqual(Object.keys(mixed.bots),['DuckDuckGo','Googlebot']);
  assert.equal(mixed.bots.DuckDuckGo.requests,20);
  assert.deepEqual(project(mixed).bots.map(x=>x.family),['DuckDuckGo','Googlebot']);
});

test('new labels participate in all four owner checks without exposing families or pairs on release',async t=>{
  const {sql,db,storage,owner}=setup(t);
  const flights=directories().get('flightweather');
  const record=run([
    ...[...directories().get('lakeprofiles').paths.keys()].slice(0,500).map(p=>item('SofyaBot',1,p)),
    ...[...flights.paths].filter(([,id])=>flights.listed.has(id)).map(([p])=>item('PetalBot',2,p)),
    ...Array.from({length:10},(_,i)=>item('YouBot',i*5,'/robots.txt')),
    item(bot,3,'/planetpapers/',75),
    ...Array.from({length:10},(_,i)=>item('Baiduspider-render',3,'/planetpapers/records/p'+i+'/',6)),
    item('SERankingBacklinksBot',3,'/brandnew/',35)
  ]);
  record.additions.brandnew=start;
  record.bots.SERankingBacklinksBot.tools.brandnew={at:3,requests:35};
  assert.equal(ownerSummary(record,null,start+DAY,start+DAY).races.length,1);
  assert.deepEqual(project(record).races,[]);
  assert.deepEqual(project(record).bots.map(x=>x.family),[bot]);
  sql.prepare('INSERT INTO edge_behaviour_days VALUES(?,?,?,?)').run(day,start+DAY,await pack(record),'{}');
  await archiveOwnerPatterns(db,start+DAY);
  assert.deepEqual(owner(day).signals.map(hit=>hit.kind),['boundary','rhythm','sitemap','split']);
  await archivePatterns(db,storage,start+DAY);
  assert.deepEqual((await publicPatterns(db,start+2*DAY)).days[0].signals,[]);
});

const steady=(family,first,count)=>Array.from({length:count},(_,i)=>item(family,first+i,'/unretained/',1,'HEAD',404));
test('minute coverage uses the full denominator, ignores partial minutes and keeps private labels private',()=>{
  const name='meta-webindexer';
  const check=(n,minutes)=>detect({...run(steady(name,0,n)),through:start+60000*minutes}).signals;
  assert.deepEqual(check(719,719),[]);
  assert.deepEqual(check(720,728),[]);
  assert.deepEqual(check(720,727.5),[{kind:'continuous',family:name,other:null,tool:null,volume:720,metric:727}]);
  assert.deepEqual(detect(run(steady('SofyaBot',0,1440))).signals,[]);
  const r=run(steady(bot,720,720));
  r.pulse.since=start+720*60000+1000;
  assert.deepEqual(detect(r).signals,[]);
  assert.doesNotMatch(JSON.stringify([project(r),ownerSummary(r,null,start+DAY,start+DAY)]),/pulse|unretained/);
});

test('repeated pauses require two bounded quiet intervals with activity in all three stretches',()=>{
  const name='SERankingBacklinksBot';
  const check=(a,b,x=30,y=30,z=30)=>detect(run([
    ...steady(name,3,x),...steady(name,3+x+a,y),...steady(name,3+x+a+y+b,z)
  ])).signals;
  assert.deepEqual(check(115,120),[{kind:'pauses',family:name,other:null,tool:null,volume:115,metric:120}]);
  for(const args of [[44,45],[116,121],[45,51],[45,45,29],[45,45,30,29],[45,45,30,30,29]])
    assert.deepEqual(check(...args),[]);
});

test('paired file roles include all statuses, both script extensions and an all-request denominator',async t=>{
  const a='Baiduspider',b=a+'-render';
  const rows=[item(a,1,'/unretained/',10),item(a,2,'/private.html',6,'GET',403),item(a,2,'/img.png',4),
    item(b,3,'/raw.json',6),item(b,4,'/app.js',5),item(b,5,'/view.mjs',5),item(b,6,'/index.HTML',4)];
  const record=run(rows);
  assert.doesNotMatch(JSON.stringify(record.pulse),/unretained|raw|private|\.js|\.png/);
  for(const bad of [rows.slice(1),[...rows,item(a,1,'/favicon.ico')],[...rows,item(b,2,'/x.geojson')]])
    assert.deepEqual(detect(run(bad)).signals,[]);
  const expected=[{kind:'render',family:a,other:b,tool:null,volume:40,metric:60}];
  assert.deepEqual(detect(record).signals,expected);
  const {sql,db,storage,owner}=setup(t);
  sql.prepare('INSERT INTO edge_behaviour_days VALUES(?,?,?,?)').run(day,start+DAY,await pack(record),'{}');
  await archiveOwnerPatterns(db,start+DAY);
  assert.equal(owner(day).signals[0].kind,'render');
  await archivePatterns(db,storage,start+DAY);
  assert.deepEqual((await publicPatterns(db,start+2*DAY-1)).days,[]);
  assert.deepEqual((await publicPatterns(db,start+2*DAY)).days[0].signals,expected);
});

test('overnight matches need a sealed, adjacent date and never infer silence across missing coverage',async t=>{
  const prev='2027-01-09';
  for(const [sealed,since,match] of [[true,0,true],[false,0,false],[true,1,false]]) {
    const {sql,db,owner}=setup(t);
    const a=run([...steady(bot,780,660),...steady(other,1260,30),...steady(other,1350,30)]);
    a.day=prev;
    a.through=start;
    a.pulse.since=start-DAY+780*60000;
    a.sampled=true;
    const b=run([...steady(bot,0,60),...steady(other,0,30)]);
    b.through=start+3600000;
    b.pulse.since=start+since*60000;
    const add=sql.prepare('INSERT INTO edge_behaviour_days VALUES(?,?,?,?)');
    add.run(prev,start,await pack(a),sealed?'{}':null);
    // An open previous checkpoint has incomplete coverage.
    if(!sealed)sql.prepare('UPDATE edge_behaviour_days SET packed=? WHERE day=?')
      .run(await pack({...a,through:start-60000}),prev);
    add.run(day,b.through,await pack(b),null);
    await archiveOwnerPatterns(db,b.through);
    const found=owner(day);
    assert.equal(found.sampled,match);
    assert.deepEqual(found.signals.map(s=>s.kind),match?['continuous','pauses']:[]);
    if(match)assert.deepEqual(found.signals.map(s=>[s.volume,s.metric]),[[720,720],[60,60]]);
  }
});

const precise=(family,t,path='/private-path/',code=200,count=1,method='GET')=>{
  const e=item(family,0,path,count,method,code);
  delete e.dimensions.datetimeMinute;
  e.dimensions.datetime=iso(start+t*1000);
  return e;
};
function captureSeconds(items,until=86400,offset=0) {
  const a=start+offset*1000;
  const x={...fixture(),day:iso(a).slice(0,10),through:a+until*1000};
  ingest(x,[...items].reverse(),a,x.through);
  return x;
}
const selected=(r,k,y)=>detect(r,null,y).signals.filter(s=>s.kind===k).map(s=>[s.volume,s.metric]);

test('a wait needs a preceding error, recent volume and an observed return, including across UTC dates',()=>{
  const check=(status=429,gap=900,count=20)=>[precise(bot,0,'/excluded/',200,500),
    precise(bot,900,'/private-path/',status,count),precise(bot,900+gap)];
  assert.deepEqual(selected(captureSeconds(check()),'backoff'),[[20,900]]);
  assert.deepEqual(selected(captureSeconds(check(503,21600)),'backoff'),[[20,21600]]);
  for(const v of [check(200),check(503,899),check(404,21601),check(503,901,19),check().slice(0,-1),
    [...check(),precise(bot,900)],[...check(),precise(bot,1060)]])
    assert.deepEqual(selected(captureSeconds(v),'backoff'),[]);
  const past=captureSeconds([precise(bot,-50,'/b/',503,21)],86400,-86400);
  const now=captureSeconds([precise(bot,960)]);
  assert.deepEqual(selected(now,'backoff',past),[[21,1010]]);
  assert.deepEqual(selected(now,'backoff',{...past,through:start-1000}),[]);
  assert.deepEqual(selected(now,'backoff',{...past,pending:[[start-1000,start]]}),[]);
  assert.deepEqual(selected(now,'backoff'),[]);
});

test('batches use all members of the size band, wait for silence and carry unfinished bursts',()=>{
  const burst=(t,n)=>precise('MJ12bot',t,'/abc/',200,n);
  const events=[burst(200,40),burst(321,44),burst(442,42),burst(700,130)];
  assert.deepEqual(selected(captureSeconds(events),'batches'),[[126,3]]);
  assert.deepEqual(selected(captureSeconds(events.slice(0,3),562),'batches'),[]);
  assert.deepEqual(selected(captureSeconds([events[0],burst(320,44),events[2]]),'batches'),[]);
  assert.deepEqual(selected(captureSeconds([events[0],burst(321,45),events[2]]),'batches'),[]);
  const previous=captureSeconds([burst(-45,22)],86400,-86400);
  const b=captureSeconds([burst(10,18),...events.slice(1)]);
  assert.deepEqual(selected(b,'batches',previous),[[126,3]]);
  assert.deepEqual(selected(b,'batches'),[]);
});

const {browserTools}=await import('../services/cloudflare-edge/inventory.mjs');
const mapNames=[...browserTools].filter(k=>!['importtrail','lakeprofiles'].includes(k)).slice(0,25);
const sweep=(t,finish='importtrail',length=20)=>[
  precise('AhrefsBot',t,'/sitemap.xml'),
  ...Array.from({length:length-1},(_,i)=>precise('AhrefsBot',t+i,'/'+mapNames[i]+'/sitemap.xml')),
  precise('AhrefsBot',t+length,'/'+finish+'/sitemap.xml')];
test('a finish is shared by time, independent of row order, and an incomplete pass stays open',async()=>{
  const first=sweep(310),second=sweep(550,'lakeprofiles'),tie=precise('AhrefsBot',570,'/importtrail/sitemap.xml');
  assert.deepEqual(selected(captureSeconds([...first,...second]),'cutoff'),[]);
  assert.deepEqual(selected(captureSeconds([...first,...second,tie]),'cutoff'),[[41,2]]);
  assert.deepEqual(selected(captureSeconds([...first,...second,tie],690),'cutoff'),[]);
  assert.deepEqual(selected(captureSeconds([...first,...sweep(550,'importtrail',19)]),'cutoff'),[]);
  assert.deepEqual(selected(captureSeconds([...first,...sweep(550).slice(1)]),'cutoff'),[]);
  const both=sweep(-10),a=captureSeconds(both.filter(x=>Date.parse(x.dimensions.datetime)<start),86400,-86400);
  const b=captureSeconds([...both.filter(x=>Date.parse(x.dimensions.datetime)>=start),...first]);
  assert.deepEqual(selected(b,'cutoff',a),[[40,2]]);
});

test('redirect matches are one-to-one in observed groups and survive the two-second checkpoint edge',async()=>{
  const path=i=>'/importtrail/private-'+i;
  const red=(t,i)=>precise(bot,t,path(i),301,5);
  const success=(t,i)=>precise(bot,t,path(i)+'/',200,7);
  const many=(n,fn)=>Array.from({length:n},(_,i)=>fn(i));
  const a=many(50,i=>red(200,i)),b=many(40,i=>success(202,i));
  const r=fixture();
  ingest(r,a,start,start+201000);
  assert.deepEqual(selected({...r,through:start+201000},'redirect'),[]);
  const restored=JSON.parse(JSON.stringify(r));
  ingest(restored,[...b,success(203,41)],start+201000,start+500000);
  assert.deepEqual(selected({...restored,through:start+500000},'redirect'),[[50,80]]);
  assert.doesNotMatch(JSON.stringify(restored),/private-/);
  assert.deepEqual(selected(captureSeconds([...a,...b.slice(0,-1),success(202,0)]),'redirect'),[]);
  assert.deepEqual(selected(captureSeconds([...a,...many(50,i=>success(200,i))]),'redirect'),[[50,100]]);
  assert.deepEqual(selected(captureSeconds([...a,...many(50,i=>success(203,i))]),'redirect'),[]);
  const y=captureSeconds(many(50,i=>red(-1,i)),86400,-86400);
  const z=captureSeconds(many(40,i=>success(1,i)));
  assert.deepEqual(selected(z,'redirect',y),[[50,80]]);
  assert.deepEqual(selected(z,'redirect'),[]);
  assert.throws(()=>ingest(r,[],start+202000,start+203000),/Discontinuous/);
});

test('private sequence names remain private and both archives recover from the same frozen checkpoint',async t=>{
  const {sql,db,storage,owner}=setup(t);
  const record=captureSeconds(['SofyaBot','SERankingBacklinksBot'].flatMap(name=>[
    precise(name,700,'/sensitive/?test',404,27),precise(name,1750)]));
  sql.prepare('INSERT INTO edge_behaviour_days VALUES(?,?,?,?)').run(day,start+DAY,await pack(record),'{}');
  await archiveOwnerPatterns(db,start+DAY);
  await archivePatterns(db,storage,start+DAY);
  assert.deepEqual(owner(day).signals.map(s=>s.family),['SERankingBacklinksBot','SofyaBot']);
  const visible=await publicPatterns(db,start+2*DAY);
  assert.deepEqual(visible.days[0].signals.map(s=>s.family),['SERankingBacklinksBot']);
  assert.doesNotMatch(JSON.stringify([visible,owner(day),project(record)]),/sequence|firstHits|sensitive|\.xml/);
});

test('directory gaps need unique successful pages, and a listed visit ends the match',()=>{
  const d=directories().get('flightweather');
  const ua='SERankingBacklinksBot/1.0';
  const outside=[...d.paths].filter(([,i])=>!d.listed.has(i)).slice(0,100);
  const listed=[...d.paths].find(([,i])=>d.listed.has(i))[0];
  const records=outside.map(([path])=>item(ua,4,path,8));
  const hits=rows=>detect(run(rows)).signals.filter(s=>s.kind==='outside');
  assert.deepEqual(hits([...records,item(ua,5,listed,1,'GET',404)]),
    [{kind:'outside',family:'SERankingBacklinksBot',other:null,tool:'flightweather',volume:100,metric:0}]);
  assert.deepEqual(hits(records.slice(1)),[]);
  assert.deepEqual(hits([...records,item(ua,5,listed)]),[]);
  assert.deepEqual(hits([...records,...records]),hits(records));
});

test('count requests to a single registered tool and browser tasks with separate denominators',()=>{
  const task='CoolCodeCheck/1.0 HeadlessChrome/160 (task)';
  const rows=[item('GPTBot',4,'/ix-ledger/?secret=private',1000),item('GPTBot',5,'/other-secret',250),
    item(task,5,'/ix-ledger/',10000),item('CoolCodeCheck/1.0 (render)',6,'/other',15000)];
  const rec=run(rows);
  assert.doesNotMatch(JSON.stringify(rec.watch),/secret|Headless|private/);
  assert.deepEqual(detect(rec).signals,[
    {kind:'focus',family:'GPTBot',tool:'ix-ledger',other:null,volume:1000,metric:80},
    {kind:'self',family:'CoolCode checks',tool:null,other:null,volume:10000,metric:40}]);
  assert.deepEqual(detect(run([...rows,item('GPTBot',5,'/somewhere/'),item('CoolCodeCheck/1.0 (render)',6,'/')])).signals,[]);
  assert.deepEqual(detect(run([rows[0],item('GPTBot',5,'/',3)])).signals,[]);
  assert.deepEqual(detect(run([item('GPTBot',4,'/unknown-slug/',9000),item(task,5,'/',9999)])).signals,[]);
  const partial=fixture();
  ingest(partial,[item(task,12,'/',10001)],start+11*60000,start+16*60000);
  assert.equal(detect(partial).partial,true);
  assert.equal(partial.watch.since,start+11*60000);
});

test('clock needs repeated completed sitemap passes, respects jitter and forgets broken runs',()=>{
  const paths=[...browserTools].slice(0,20).map(tool=>'/'+tool+'/sitemap.xml');
  const get=(times,count=20)=>{
    const r=fixture();
    const events=times.flatMap(t=>['/sitemap.xml',...paths.slice(0,count)].map((path,i)=>{
      const row=item('SeltzSitemapFetcher/1.0',Math.floor(t/60),path);
      row.dimensions.datetime=iso(start+(t+i)*1000);
      return row;
    }));
    ingest(r,events,start,start+DAY);
    return detect(r).signals.filter(s=>s.kind==='clock');
  };
  assert.deepEqual(get([120,10928,21719,32518]),[
    {kind:'clock',family:'SeltzSitemapFetcher',other:null,tool:null,volume:4,metric:180}]);
  assert.deepEqual(get([120,10928,21719],19),[]);
  assert.deepEqual(get([120,10928,21500,32300]),[]);
  assert.deepEqual(get([120,10928,21500,32300,43100]).map(x=>x.volume),[3]);
});

test('the four watch checks respect the release date and immutable daily archive',async t=>{
  const {sql,db,storage,owner}=setup(t);
  const record=run([item('GPTBot',10,'/ix-ledger/',1100),item('CoolCodeCheck/1.0 (task)',1,'/',12000)]);
  assert.equal(detect({...record,day:'2026-12-27'}).signals.length,0);
  sql.prepare('INSERT INTO edge_behaviour_days VALUES(?,?,?,?)').run(day,start+DAY,await pack(record),'{}');
  await archiveOwnerPatterns(db,start+DAY);
  assert.deepEqual(owner(day).signals.map(s=>s.kind),['focus','self']);
  await archivePatterns(db,storage,start+DAY);
  assert.deepEqual((await publicPatterns(db,start+2*DAY-1)).days,[]);
  const released=(await publicPatterns(db,start+2*DAY)).days;
  assert.deepEqual(released[0].signals.map(s=>s.kind),['focus','self']);
  assert.doesNotMatch(JSON.stringify(released),/watch|names|checksFrom|userAgent|task\)/);
});

import {makeHttpCases,publicHttpCases,mergeEvidence} from '../services/cloudflare-edge/http-cases.mjs';
import {salmonIds} from '../services/cloudflare-edge/salmon-reference.mjs';
import {publicWatches} from '../services/cloudflare-edge/patterns.mjs';
const http=record=>makeHttpCases(record,start+DAY,publicWatches);

test('HTTP cases combine triggers, count distinct reference IDs and retain no arbitrary path',()=>{
  assert.equal(new Set(salmonIds).size,3815);
  const items=salmonIds.slice(0,100).flatMap((key,i)=>[
    item(bot,14,'/salmonlines/'+key+'?secret=hidden',10,'GET',404),
    item(bot,14,'/salmonlines/'+key+'/',1,'GET',404),
    item(bot,16,'/salmonlines/series/'+key+'/',1,i<50?'GET':'HEAD',i%2?304:200),
    item(other,16,'/salmonlines/series/'+key+'/')
  ]);
  const control=run([...items.slice(0,-4),item(bot,14,'/salmonlines/99999999-9999',1,'GET',404)]);
  assert.equal(http(control)[0].gap,null);
  const record=run([...items,item(bot,18,'/salmonlines/',5000,'HEAD',301),
    item(bot,300,'/',43800),item('SofyaBot',0,'/',70000)]);
  const [file]=http(record);
  assert.equal(http(record).length,1);
  assert.deepEqual(file.gap,{unique:100,paired:50});
  assert.deepEqual(file.top,{tool:'salmonlines',requests:6200});
  assert.deepEqual(file.reasons,['gap','burst','volume','missing','redirects','tool']);
  assert.equal(file.requests,50000);
  assert.equal(file.bins.length,96);
  assert.doesNotMatch(JSON.stringify([record.salmon,file]),/secret|hidden|salmonlines\/|99999999/);
  assert.equal(JSON.stringify(project(record)).includes('salmonlines/'),false);
});

test('launch evidence union is idempotent, keyed by name and day and safe against invalid ordinals',()=>{
  const day='2026-12-30',record={day,salmon:{Googlebot:{0:2}}};
  const seed={day,salmon:{Googlebot:{0:1,1:3}}};
  mergeEvidence(record,seed,publicWatches);
  mergeEvidence(record,seed,publicWatches);
  assert.deepEqual(record.salmon,{Googlebot:{0:3,1:3}});
  assert.throws(()=>mergeEvidence(fixture(),seed,publicWatches));
  assert.throws(()=>mergeEvidence(record,{day,salmon:{Googlebot:{3815:3}}},publicWatches));
  assert.throws(()=>mergeEvidence(record,{day,salmon:{private:{100:3}}},publicWatches));
});

test('rolling windows cross quarter hours, partial histories and small complements stay hidden',()=>{
  const observations=[item(bot,14,'/',1000),item(bot,18,'/',1000),item(bot,33,'/',20),item(bot,72,'/',4)];
  const record=run(observations);
  const [file]=http(record);
  assert.equal(file.peak,2000);
  assert.deepEqual(file.bins.slice(0,6),[1000,1000,null,0,null,0]);
  assert.equal(http(run([item(bot,14,'/',1000),item(bot,19,'/',1000)])).length,0);
  const partial=makeHttpCases(record,start+80*60000,publicWatches)[0];
  assert.equal(partial.partial,true);
  assert.equal(partial.bins[6],null);
  const legacy=run([item(bot,20,'/salmonlines/',6000,'GET',404),item(bot,25,'/',7)]);
  legacy.pulse.since+=1000;
  assert.equal(http(legacy).length,0);
  legacy.bots[bot].requests=6020;
  const [earlier]=http(legacy);
  assert.equal(earlier.bins,null);
  assert.equal(earlier.top,null);
  assert.equal(earlier.peak,null);
});

test('one private checkpoint per update, embargo to UTC day + 2 and strict permanent release',async t=>{
  const {sql,db,owner}=setup(t);
  const saved=run([item(bot,0,'/',1300,'GET',404),item(bot,7,'/',500)]);
  const insert=sql.prepare('INSERT OR REPLACE INTO edge_behaviour_days(day,captured_ms,packed,published) VALUES (?,?,?,?)');
  const t1=start+900000;
  insert.run(day,t1,await pack({...saved,through:t1}),null);
  await archiveOwnerPatterns(db,t1);
  assert.equal(owner(day).httpCases[0].partial,true);
  assert.equal((await publicHttpCases(db,start+2*DAY)).cases.length,0);
  insert.run(day,start+DAY,await pack({...saved,through:start+DAY}),'{}');
  await archiveOwnerPatterns(db,start+DAY);
  await archiveOwnerPatterns(db,start+DAY);
  assert.equal((await publicHttpCases(db,start+2*DAY-1)).cases.length,0);
  const result=await publicHttpCases(db,start+2*DAY);
  assert.deepEqual(result,{version:1,cases:http(saved)});
  assert.equal((await publicHttpCases(db,start+62*DAY)).cases.length,0);
  const row=owner(day);
  assert.equal(row.httpCases[0].partial,false);
  row.httpCases[0].headers='private';
  sql.prepare('UPDATE edge_pattern_private SET summary=? WHERE day=?').run(JSON.stringify(row),day);
  await assert.rejects(publicHttpCases(db,start+2*DAY));
});
