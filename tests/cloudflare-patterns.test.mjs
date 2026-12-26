import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {DAY,iso} from '../services/cloudflare-edge/history.mjs';
import {ingest,project,ownerSummary} from '../services/cloudflare-edge/behaviour.mjs';
import {archivePatterns,detect,publicPatterns} from '../services/cloudflare-edge/patterns.mjs';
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
  assert.deepEqual(r.signals,[{kind:'split',family:bot,other,tool:'planetpapers',volume:220,metric:100}]);
  assert.doesNotMatch(JSON.stringify(rec),/private-route|with-private-text|unknown\/path/);
  assert.doesNotMatch(JSON.stringify([project(rec),ownerSummary(rec,null,start+DAY,start+DAY)]),/slots|blocks|patterns|rules/);
  for(const sample of [rows(other,15),rows(bot,14),rows(other,14,9),rows(other,14).map(x=>({...x,dimensions:{...x.dimensions,edgeResponseStatus:301}})),[item(other,14,'/planetpapers/records/single/',1000)]])
    assert.equal(detect(run([root,...sample])).signals.length,0);
});

test('sealing is required, repeats cannot overwrite history, two UTC boundaries and editorial pins are enforced',async t=>{
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(readFileSync(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8'));
  const db={prepare(q){const s=sql.prepare(q);return {bind(...p){return {
    all:()=>({results:s.all(...p)}),first:()=>s.get(...p),run:()=>s.run(...p)
  }}}}};
  const cache=new Map(),storage={get:k=>cache.get(k),put:(k,v)=>cache.set(k,v)};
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
