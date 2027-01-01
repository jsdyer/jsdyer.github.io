import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';
import {DAY,dayOf,iso} from '../services/cloudflare-edge/history.mjs';
import {archivePorts,portDay,portWindow} from '../services/cloudflare-edge/ports.mjs';
import {publicTrails} from '../services/cloudflare-edge/trails.mjs';

const start=Date.parse('2026-12-26'),now=Date.parse('2027-01-01T12:00:00Z'),minute=60000;
const schema=await readFile(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8');
const row=(host,t=start,count=1,sampleInterval=1)=>({
  count,dimensions:{datetimeMinute:iso(t),clientRequestHTTPHost:host},avg:{sampleInterval}});
const day=dayOf(start);
function setup(t,source){
  const sql=new DatabaseSync(':memory:');
  sql.exec(schema);
  t.after(()=>sql.close());
  for(let i=0;i<10;i++){
    const stamp=dayOf(start+i*DAY);
    sql.prepare('INSERT INTO edge_days(day,until_ms,limited,packed,published) VALUES(?,?,?,?,?)')
      .run(stamp,start+(i+1)*DAY,0,'private',JSON.stringify({day:stamp,bots:[]}));
  }
  const calls=[],state=new Map(),queries=[];
  const db={prepare(q){
    queries.push(q);
    const st=sql.prepare(q);
    return {bind(...args){return {all:()=>({results:st.all(...args)}),run:()=>st.run(...args)};}};
  }};
  const storage={get:k=>state.get(k),put:(k,v)=>state.set(k,v)};
  const tick=(at,token='stub')=>archivePorts({ARCHIVE:db,ZONE_ANALYTICS_TOKEN:token},storage,at,
    async(_env,params,query,dataset)=>{
      calls.push({params,query,dataset});
      return source?source(Date.parse(params.start)): [row('coolcode.ca:1234',Date.parse(params.start),12)];
    });
  const reports=()=>sql.prepare('SELECT * FROM edge_port_days ORDER BY day').all();
  return {db,sql,tick,calls,state,queries,reports};
}

test('numeric Host labels only, deduplicated within a minute across both spellings, adaptive counts used once',()=>{
  const data=portDay(day,[
    row('coolcode.ca:1234',start,3,2.5),row('WWW.coolcode.ca:1234'),row('coolcode.ca:0001'),
    row('coolcode.ca:1234',start+minute),row('coolcode.ca:65535',start+DAY-minute),
    ...['coolcode.ca:80','coolcode.ca:0443','coolcode.ca:-50','coolcode.ca:0','coolcode.ca:65536',
      'intake.coolcode.ca:5555','coolcode.ca.example:123','www.coolcode.ca:abc','other.test:123',
      'coolcode.ca:9988/path','www.coolcode.ca:6060?x=sensitive','coolcode.ca:443:555','coolcode.ca']
      .map(host=>row(host))
  ]);
  assert.deepEqual(data,{day,sampled:1,requests:7,peak_distinct:2,totals:'[[1,1],[1234,5],[65535,1]]'});
  assert.doesNotMatch(JSON.stringify(data),/sensitive|coolcode|path|T00:/);
});

test('incomplete and malformed provider groups never become measured zeros',()=>{
  const host='coolcode.ca:9876',r=row(host);
  for(const bad of [null, Array(1500).fill(r),[r,r],[row(host,start-1)],[row(host,start+DAY)],
    [row(host,start+1)],[row(host,start,0)],[row(host,start,1,0)],[row(null)], [{}],
    [row(host,start,Number.MAX_SAFE_INTEGER),row(host,start+minute)]])
    assert.throws(()=>portDay(day,bad));
  assert.equal(portDay(day,[]).requests,0);
});

test('full fixed windows only, with small counts withheld, observed zero preserved and no labels released',()=>{
  const block=n=>Array.from({length:5},(_,i)=>{
    const t=start+i*DAY;
    return portDay(dayOf(t),i===0&&n?[row('coolcode.ca:8080',t,n)]:[]);
  });
  const base={version:1,start:day,sampled:false};
  assert.deepEqual(portWindow(block(0)),{...base,requests:0,distinct:0,peakDistinct:0});
  for(const n of [1,9])
    assert.deepEqual(portWindow(block(n)),{...base,requests:null,distinct:null,peakDistinct:null});
  assert.deepEqual(portWindow(block(10)),{...base,requests:10,distinct:1,peakDistinct:1});
  const records=block(10);
  assert.throws(()=>portWindow(records.slice(1)));
  assert.throws(()=>portWindow([...records.slice(1),portDay(dayOf(start+5*DAY),[])]));
  assert.throws(()=>portWindow([records[1],...records.slice(1)]));
  for(const patch of [{requests:11},{peak_distinct:2},{totals:'[[443,10]]'},{totals:'[[8080,8],[8080,2]]'}])
    assert.throws(()=>portWindow([{...records[0],...patch},...records.slice(1)]));
});

test('one query per closed UTC date, aggregate publication only on block end after 24-hour hold',async t=>{
  const {db,sql,state,tick,calls,queries,reports}=setup(t,stamp=>[
    row('coolcode.ca:2345',stamp,4),row('coolcode.ca:'+ (6200+(stamp-start)/DAY),stamp,1,2)
  ]);
  await tick(now,'');
  await tick(start+DAY+15*minute-1);
  assert.equal(calls.length,0);
  for(let i=0;i<6;i++){
    assert.equal(await tick(now+i*20000),i<5);
    const {params,query,dataset}=calls[i];
    assert.equal(dataset,'httpRequestsAdaptiveGroups');
    assert.deepEqual(params,{start:iso(start+i*DAY),end:iso(start+(i+1)*DAY)});
    assert.match(query,/limit:1500/);
    assert.match(query,/requestSource:"eyeball",clientRequestHTTPHost_like:"%:%"/);
    assert.match(query,/dimensions\{datetimeMinute clientRequestHTTPHost\}/);
    assert.doesNotMatch(query,/clientIP|userAgent|Path|Referer/);
    const count=queries.length;
    await tick(now+i*20000+10000);
    assert.equal(queries.length,count);
  }
  assert.equal(calls.length,6);
  assert.equal(reports().length,6);
  assert.equal(reports().filter(r=>r.published).length,1);
  assert.doesNotMatch(JSON.stringify([...state]),/coolcode|2345|6200/);
  const before=await publicTrails(db,start+6*DAY-1);
  assert.ok(before.days.every(d=>!d.portWindow));
  const after=await publicTrails(db,start+6*DAY);
  const panel={version:1,start:day,sampled:true,requests:25,distinct:6,peakDistinct:2};
  assert.deepEqual(after.days.filter(d=>d.portWindow).map(d=>[d.day,d.portWindow]),[['2026-12-30',panel]]);
  assert.doesNotMatch(JSON.stringify(after),/coolcode|2345|6200|totals/);
  assert.equal(queries.at(-1).includes('totals'),false);
  await tick(start+7*DAY+15*minute-1);
  assert.equal(calls.length,6);
  await tick(start+7*DAY+15*minute);
  assert.equal(calls.length,7);
  assert.equal(calls.at(-1).params.start,iso(start+6*DAY));
  sql.prepare('UPDATE edge_port_days SET published=?').run(JSON.stringify({...panel,secret:'private'}));
  const scrubbed=await publicTrails(db,now);
  assert.deepEqual(scrubbed.days.filter(d=>d.portWindow).map(d=>d.portWindow),[panel]);
  sql.prepare("UPDATE edge_port_days SET published=? WHERE day='2026-12-30'")
    .run(JSON.stringify({...panel,distinct:1}));
  assert.ok((await publicTrails(db,now)).days.every(d=>!d.portWindow));
  sql.exec('DROP TABLE edge_port_days');
  assert.deepEqual((await publicTrails(db,now)).days.map(d=>d.day),after.days.map(d=>d.day));
});

test('older unavailable day never blocks the next dates, delayed fills repair only complete periods',async t=>{
  let recovering=false;
  const {db,calls,reports,tick,state}=setup(t,stamp=>{
    if(stamp===start&&!recovering)throw Error('offline');
    if(stamp===start+5*DAY)throw Error('range');
    return [row('coolcode.ca:8080',stamp,2)];
  });
  for(let i=0;i<6;i++)await tick(now+i*20000);
  assert.equal(calls.length,6);
  assert.equal(reports().length,4);
  assert.ok((await publicTrails(db,now)).days.every(d=>!d.portWindow));
  await tick(now+15*minute-1);
  assert.equal(calls.length,6);
  recovering=true;
  await tick(now+15*minute);
  assert.equal(calls.length,7);
  assert.equal(reports().length,5);
  assert.equal((await publicTrails(db,now)).days.at(-1).portWindow.requests,10);
  const first=reports().slice(0,5);
  await tick(now+DAY);
  assert.equal(calls.length,8);
  assert.equal(calls.at(-1).params.start,iso(start+6*DAY));
  assert.deepEqual(reports().slice(0,5),first);
  state.clear();
  await tick(now+DAY+minute);
  assert.deepEqual(reports().slice(0,5),first);
});

test('truncation retries twice at most and a schema outage does not poll on each tick',async t=>{
  const {db,tick,calls,queries,sql,reports}=setup(t,stamp=>Array(1500).fill(row('coolcode.ca:1234',stamp)));
  const at=start+DAY+15*minute;
  await tick(at);
  await tick(at+15*minute);
  await tick(at+135*minute);
  await tick(at+500*minute);
  assert.equal(calls.length,3);
  assert.deepEqual(reports(),[]);
  sql.exec('DROP TABLE edge_port_days');
  await assert.rejects(tick(at+DAY),/deferred/);
  const n=queries.length;
  await tick(at+DAY+minute);
  assert.equal(queries.length,n);
  assert.deepEqual((await publicTrails(db,at+DAY)).days.map(d=>d.day),[day]);
});
