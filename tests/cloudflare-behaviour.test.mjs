import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFile} from 'node:fs/promises';
import {archiveBehaviour,capture,publicBehaviour,project,ingest} from '../services/cloudflare-edge/behaviour.mjs';
import {directories} from '../services/cloudflare-edge/directory-reference.mjs';
import {DAY,FIRST,dayOf,iso} from '../services/cloudflare-edge/history.mjs';
import {unpack} from '../services/cloudflare-edge/collector.mjs';

const schema=await readFile(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8');
const minute=60000, launch=Date.parse(FIRST), start=launch-launch%DAY;
const name='KeenableBot';
const item=(p,ms,n=1,code=200,agent=name,method='GET')=>({
  dimensions:{clientRequestPath:p,datetimeMinute:iso(ms),userAgent:agent,
    clientRequestHTTPMethodName:method,edgeResponseStatus:code},
  avg:{sampleInterval:1},sum:{edgeResponseBytes:100*n},count:n});
function setup(t) {
  const sqlite=new DatabaseSync(':memory:');
  t.after(()=>sqlite.close());
  sqlite.exec(schema);
  const db={prepare(sql) {
    const q=sqlite.prepare(sql);
    return {all:()=>({results:q.all()}),bind(...args){
      return {all:()=>({results:q.all(...args)}),first:()=>q.get(...args),run:()=>q.run(...args)};
    }};
  }};
  const state=new Map(),storage={get:k=>state.get(k),put:(k,v)=>state.set(k,v)};
  const tick=(at,ids,get=()=>[])=>archiveBehaviour({ARCHIVE:db,ZONE_ANALYTICS_TOKEN:'test'},storage,at,()=>({ids}),get);
  const saved=at=>sqlite.prepare('SELECT * FROM edge_behaviour_days WHERE day=?').get(dayOf(at));
  return {db,sqlite,tick,saved};
}

test('three exact v1 cohorts, first-day gap, repeats, return and feed spacing',async t=>{
  const {db,saved}=setup(t);
  const dirs=directories();
  assert.deepEqual([...dirs.values()].map(d=>[d.listed.size,d.paths.size-d.listed.size]),
    [[489,2880],[186,4217],[2527,192]]);
  const d=dirs.get('gamblingregulatorwatch');
  const outside=[...d.paths.keys()].filter(p=>!d.listed.has(d.paths.get(p)));
  const at=start+DAY/2;
  const records=outside.slice(0,110).map(path=>item(path,at,2));
  records[0].avg.sampleInterval=2;
  records.push(item('/unknown/with-a-secret',at,10,301,'KeenableBot/1.0 private-agent'),
    item('/new.json',at,12),item('/new.csv',at,33),item('/ignore',at,10,200,'CoolCodeCheck/1.0'),
    item('/unrelated',at,100,200,'Browser https://example.org/KeenableBot'));
  for(let i=0;i<15;i++)records.push(item('/latest/feed.xml',at+i*11*minute,1,304,name,'HEAD'));
  await capture(db,dayOf(start),start+DAY+20*minute,()=>records);
  const r=saved(start);
  assert.doesNotMatch(JSON.stringify(await unpack(r.packed)),/private-agent|secret|new\.csv|unrelated|https|Browser|CoolCodeCheck/);
  const row=JSON.parse(r.published), bot=row.bots[0];
  assert.equal(row.bots.length,1);
  assert.equal(row.sampled,true);
  assert.equal(row.partial,true);
  assert.deepEqual(bot.directories.gamblingregulatorwatch,
    {listed:0,unlisted:110,distinct:110,hits:220,repeats:110,medianReturn:null,returning:null,gap:true});
  assert.equal(bot.feeds.latest.checks,15);
  assert.equal(bot.feeds.latest.median,11);
  assert.ok(bot.feeds.latest.bins.every(n=>!n));
  assert.equal(bot.redirects,10);
  assert.equal(bot.bytes,29000);
  assert.deepEqual(bot.formats,{html:220,json:12,csv:33,xml:0,other:0,download:0});
  await capture(db,dayOf(start+DAY),start+2*DAY+20*minute,()=>outside.slice(15,120).map(p=>item(p,at+DAY)));
  const next=JSON.parse(saved(start+DAY).published);
  assert.equal(next.bots[0].directories.gamblingregulatorwatch.returning,95);
  assert.ok(next.previous);
  assert.deepEqual(await publicBehaviour(db,start+2*DAY-1),{version:1,days:[],comparison:null});
  assert.deepEqual((await publicBehaviour(db,start+2*DAY)).days,[row]);
  assert.deepEqual((await publicBehaviour(db,start+62*DAY)).days,[next]);
  await capture(db,dayOf(start),start+10*DAY,()=>assert.fail());
  assert.deepEqual(saved(start),r);
});

test('catalogue baseline, delayed addition, no restart on relisting, first eligible homepage',async t=>{
  const {tick,sqlite,saved}=setup(t);
  const at=start+DAY+20*minute;
  await tick(at,['baseline']);
  await tick(at+30*minute,['baseline','added','robotwatch','secret?bad','abc/def','no-hit']);
  await tick(at+60*minute,['baseline']);
  await tick(at+90*minute,['baseline','added']);
  assert.equal(sqlite.prepare('SELECT count(*) n FROM edge_catalogue_arrivals').get().n,2);
  await tick(at+DAY,['baseline','added'],()=>[
    item('/baseline/',at,10),item('/added/',at,10),item('/added/',at+50*minute,1),
    item('/added/',at+45*minute,1),item('/added/app.js',at+32*minute,8),
    item('/no-hit/',at+31*minute,9)]);
  const row=JSON.parse(saved(at).published);
  assert.deepEqual(row.races,[{tool:'added',since:iso(at+30*minute),minutes:15,family:name}]);
  assert.equal(row.previous,true);
});

test('truncated parents are discarded, failure retains a checkpoint, unsigned comparisons never appear',async t=>{
  const {db,sqlite,saved}=setup(t);
  let i=0;
  const query=p=>{
    if(++i%2)return Array(5000).fill({});
    return [item('/ok/',Math.floor(Date.parse(p.start)/minute)*minute,10)];
  };
  assert.equal(await capture(db,dayOf(start),start+DAY,query),false);
  const interim=saved(start);
  assert.equal(interim.published,null);
  await assert.rejects(capture(db,dayOf(start),start+DAY+minute,()=>{throw Error('offline');}));
  assert.deepEqual(saved(start),interim);
  await capture(db,dayOf(start),start+DAY+2*minute,()=>[]);
  assert.equal(JSON.parse(saved(start).published).bots[0].requests,20);
  sqlite.prepare('INSERT INTO edge_comparisons VALUES(?,?)').run(dayOf(start),'{"arbitrary":"not approved"}');
  assert.equal((await publicBehaviour(db,start+3*DAY)).comparison,null);
});

test('suppression covers small residuals, missing day cannot imply zero revisits',()=>{
  const at=start+DAY/2, record={day:dayOf(start),bots:{},additions:{}};
  ingest(record,[item('/a.json',at,15),item('/a.csv',at,12),item('/c/',at,3),
    item('/x',at,13,301),item('/e',at,3,503),item('/t',at,4,200,'Googlebot')],launch,start+DAY);
  const row=project(record,{day:dayOf(start-2*DAY)});
  assert.equal(row.previous,false);
  assert.equal(row.bots.length,1);
  assert.equal(row.bots[0].redirects,null);
  const published=Object.values(row.bots[0].formats);
  assert.ok(published.every(n=>n===0||n>=10));
  assert.ok(30-published.reduce((s,n)=>s+n,0)>=10);
});

test('median time to return spans quiet days, including ordinary repeats but never an archive gap',async t=>{
  const {db,saved}=setup(t);
  const paths=[...directories().get('flightweather').paths.keys()].slice(0,10);
  const run=async(day,offset,twice=false)=>{
    const base=start+day*DAY;
    const records=paths.map(path=>item(path,base+offset*minute));
    if(twice)records.push(...paths.map(path=>item(path,base+(offset+11)*minute)));
    await capture(db,dayOf(base),base+DAY+minute,()=>records);
    return JSON.parse(saved(base).published).bots[0].directories.flightweather;
  };
  assert.equal((await run(0,900,true)).medianReturn,11);
  await capture(db,dayOf(start+DAY),start+2*DAY+minute,()=>[]);
  const third=await run(2,30);
  assert.equal(third.returning,0);
  assert.equal(third.medianReturn,2*1440+30-911);
  assert.equal((await run(4,45)).medianReturn,null);
});

test('four-hour fallback, download grouping and safe redirect ranges, including legacy partially collected days',()=>{
  const at=start+DAY/2;
  const items=[item('/file.xlsx',at,220),item('/file.pdf',at,50),item('/data.csv.gz',at,84),
    item('/files',at,500,301),item('/files',at,3,500),item('/index.html',at,200)];
  for(let i=0;i<48;i++)items.push(item('/latest/feed.xml',at+i*10*minute));
  for(const version of [1,2]) {
    const record={day:dayOf(start),version,bots:{},additions:{}};
    ingest(record,items,launch,start+DAY);
    const bot=project(record).bots[0];
    assert.deepEqual(bot.feeds.latest.groups,[0,0,0,24,24,0]);
    assert.equal(bot.redirects,null);
    assert.equal(bot.redirectBand,4);
    assert.equal(bot.formats.download,version===1?undefined:354);
    assert.equal(bot.formats.other,version===1?354:0);
    ingest(record,[item('/files',at,105,301)],launch,start+DAY);
    const exact=project(record).bots[0];
    assert.equal(exact.redirectBand,undefined);
  }
});

test('protect a small residual without unnecessarily concealing the main page and data comparison',()=>{
  const at=start+DAY/2;
  for(const version of [1,2]) {
    const record={version,day:dayOf(start),bots:{},additions:{}};
    ingest(record,[item('/record/',at,130),item('/table.json',at,22),
      item('/index.xml',at,25),item('/icon.svg',at,4)],launch,start+DAY);
    const counts=project(record).bots[0].formats;
    assert.equal(counts.html,130);
    assert.equal(counts.json,22);
    assert.equal(counts.xml,undefined);
    assert.equal(counts.other,undefined);
  }
});
