import {upgradeTraffic} from './traffic-schema.mjs';
import test from "node:test";
import assert from "node:assert/strict";
import {DatabaseSync} from "node:sqlite";
import {readFile} from "node:fs/promises";

const source=await readFile(new URL("../services/cloudflare-visitor/worker.js",import.meta.url),"utf8");
const {default:worker,stats,recordReach,readReach,countEvent,reachBits,reachEstimate,compactCounterDay,incidentSummary}=await import(
  "data:text/javascript;base64,"+Buffer.from(source+"\nexport {stats,recordReach,readReach,countEvent,reachBits,reachEstimate,compactCounterDay,incidentSummary};").toString("base64"));
const secret="test only / not a deployed secret";
const origin="https://coolcode.ca";
const base="https://example.org";
const view=tool=>({tool,type:"pageview",experiment:"",variant:""});
const addr="192.0.2.17";

function setup(t) {
  const sql=new DatabaseSync(":memory:");
  t.after(()=>sql.close());
  sql.exec(`CREATE TABLE counts(day TEXT,tool TEXT,experiment TEXT,variant TEXT,type TEXT,total INTEGER,
    PRIMARY KEY(day,tool,experiment,variant,type));
    CREATE TABLE reports(status TEXT);
    CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT);
    CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client));`);
  upgradeTraffic(sql);
  const db={
    prepare(query) {
      return {args:[],bind(...args){this.args=args;return this;},
        exec(){return {results:sql.prepare(query).all(...this.args)};},
        async first(field){const row=this.exec().results[0];return field ? row?.[field] : row;}};
    },
    async batch(items){return items.map(stmt=>stmt.exec());}
  };
  return {db,sql,
    async add(at,ip=addr,tool="atip"){
      const now=new Date(at);
      await countEvent(db,view(tool),now);
      await recordReach(db,view(tool),now,ip,secret);
    },
    async read(at,query="hours=48"){
      return (await stats(db,new URL(base+"/admin/stats?"+query),new Date(at))).body;
    }};
}

test("one source stays one across three UTC dates, separate tools and reporting-day changes",async t=>{
  const {add,read,sql}=setup(t);
  const at="2026-12-23T08:17Z";
  await add("2026-12-21T08:16Z","192.0.2.5");
  for (const time of ["21T08:17","21T23:59","22T00:00","22T23:59","23T08:16","23T08:16"])
    await add("2026-12-"+time+"Z");
  await add("2026-12-23T08:16Z",addr,"nightfinder");
  await add(at,"192.0.2.2");
  const report=await read(at);
  assert.deepEqual(report.reach,[{tool:"atip",measured:6,estimate:1},{tool:"nightfinder",measured:1,estimate:1}]);
  const {minutes,...totals}=report.breakdown[0];
  assert.deepEqual(totals,{tool:"atip",peak:2,earlier:3,later:3});
  assert.equal(Object.keys(minutes).length,5);
  assert.equal(minutes[Date.parse(at)/60000-1],2);
  assert.equal(minutes[Date.parse(at)/60000],undefined);
  assert.equal(Object.values(minutes).reduce((n,a)=>a+n,0),6);
  assert.equal(report.compare,true);
  assert.equal(report.totalViews,7);
  const today=await read(at,"days=1");
  assert.deepEqual(today.reach[0],{tool:"atip",measured:3,estimate:2});
  const week=await read(at,"days=7");
  assert.equal("reach" in week,false);
  assert.deepEqual(week.breakdown[0],{tool:"atip",peak:3,earlier:3,later:2});
  assert.equal((await read(at,"hours=1")).reach[0].measured,2);
  assert.equal((await read("2026-12-24T00:00Z")).reach[0].estimate,2);
  assert.equal((await read("2026-12-26T00:00Z")).reach.length,0);
  assert.equal(sql.prepare("SELECT count(*) n FROM reach_minutes").get().n,0);
  assert.equal((await read("2026-12-26T00:00Z","days=7")).totalViews,9);
});

test("1,783 repeats and a mixed audience produce distinct results without address lists",async t=>{
  const {db,sql,read}=setup(t);
  const now=new Date("2026-12-23T02:30Z");
  for(const tool of ["atip","nightfinder"]) {
    for(let i=0;i<1783;i++){
      await countEvent(db,view(tool),now);
      await recordReach(db,view(tool),now,tool==="atip"?addr:"2001:db8::"+(i%600).toString(16),secret);
    }
  }
  const r=await read("2026-12-23T02:31Z");
  assert.equal(r.reach[0].estimate,1);
  assert.equal(r.reach[1].measured,1783);
  assert.ok(Math.abs(r.reach[1].estimate-600)<30);
  const saved=sql.prepare("SELECT * FROM reach_minutes").all();
  assert.equal(saved.length,2);
  assert.deepEqual(Object.keys(saved[0]),["minute","tool","measured","a","b","c"]);
  for(const doc of [r,saved]) for(const value of [addr,secret,"2001:db8:"]) assert.ok(!JSON.stringify(doc).includes(value));
  assert.deepEqual(Object.keys(r.reach[0]),["tool","measured","estimate"]);
  assert.ok(!r.compare);
  assert.equal(reachEstimate(new Uint32Array(128).fill(0xffffffff),90000),null);
});

test("bitmaps rotate, opt-outs and missing signals do not invent a shared address",async t=>{
  const {db,sql,read,add}=setup(t);
  const at="2026-12-23T03:00Z", now=new Date(at);
  const current=await reachBits(secret,addr,"atip",12);
  assert.notDeepEqual(current,await reachBits(secret,addr,"nightfinder",12));
  assert.notDeepEqual(current,await reachBits(secret,addr,"atip",15));
  assert.notDeepEqual(current,await reachBits("new key",addr,"atip",12));
  for(const tool of ["site","noticeguide","pwncheck-kanon"]) await add(at,addr,tool);
  for(const type of ["impression","click"]) await recordReach(db,{...view("atip"),type},now,addr,secret);
  await add(at,null);
  await countEvent(db,view("atip"),now);
  await recordReach(db,view("atip"),now,addr,null);
  assert.equal(sql.prepare("SELECT COUNT(*) n FROM reach_minutes").get().n,0);
  await add(at);
  const partial=await read("2026-12-23T03:01Z","hours=1");
  assert.equal(partial.tools.find(r=>r.tool==="atip").views,3);
  assert.deepEqual(partial.reach,[{tool:"atip",measured:1,estimate:1}]);
});

test("private API and public event gates, no-store, accepted counts survive reach outages",async t=>{
  const {db,sql}=setup(t);
  const env={DB:db,TOOL_REACH_KEY:secret};
  const send=(headers={})=>worker.fetch(new Request(base+"/event",{method:"POST",headers:{
    Origin:origin,"Content-Type":"text/plain","CF-Connecting-IP":addr,...headers},
    body:JSON.stringify({tool:"atip",type:"pageview",address:"ignored",unique:"ignored"})}),env);
  for(const signal of ["DNT","Sec-GPC"]) assert.equal((await send({[signal]:"1"})).status,204);
  assert.equal(sql.prepare("SELECT count(*) n FROM limits").get().n,0);
  assert.equal((await send()).status,204);
  assert.equal(sql.prepare("SELECT measured FROM reach_minutes").get().measured,1);
  sql.exec("DROP TABLE reach_minutes; CREATE TABLE reach_minutes(broken TEXT);");
  assert.equal((await send()).status,204);
  assert.equal(sql.prepare("SELECT total FROM counts").get().total,2);
  const today=(await stats(db,new URL(base+"/admin/stats?days=1"),new Date())).body;
  assert.equal(today.reach,null);
  assert.equal(today.totalViews,2);
  for(const path of ["/admin/stats?hours=48","/admin/stats?days=1"]){
    const response=await worker.fetch(new Request(base+path),env);
    assert.equal(response.status,401);
    assert.equal(response.headers.get("Cache-Control"),"no-store");
    assert.ok(!("reach" in await response.json()));
  }
});

test("one-hour single-address rows distinguish one explorer from many, including midnight",async t=>{
  const {db,add,sql}=setup(t);
  const first="2026-12-23T23:57Z", next="2026-12-24T00:02Z";
  for(let i=0;i<7;i++) await add(first,addr,"nightfinder");
  for (const tool of ["atip","translink","carecompass"]) await add(next,addr,tool);
  await add(next,"192.0.2.77","datadrawer");
  await add(next,"192.0.2.88","carecompass");
  const read=async (at,period)=> (await stats(db,new URL(base+"/admin/stats?"+period),new Date(at),secret)).body;
  const r=await read("2026-12-24T00:03Z","hours=1"), b=r.breadth;
  assert.equal(b.total,3);
  assert.deepEqual(b.bands,[2,0,1,0,0]);
  assert.equal(b.singleTools,4);
  assert.equal(b.singleAudience,2);
  assert.equal(b.measured,12);
  assert.deepEqual(b.rows.find(s=>s.tool==="carecompass"),{tool:"carecompass",measured:2,only:1,other:1});
  assert.deepEqual(b.rows.find(s=>s.tool==="nightfinder"),{tool:"nightfinder",measured:7,only:0,other:1});
  assert.equal((await read("2026-12-24T00:02Z","hours=1")).breadth.total,1);
  assert.equal((await read("2026-12-24T00:03Z","days=1")).breadth.measured,5);
  assert.equal((await read("2026-12-24T00:03Z","days=7")).breadth,undefined);
  assert.equal((await read("2026-12-25T00:03Z","hours=48")).breadth.total,3);
  for (const value of [addr,secret,"192.0.2.","spots","offset","bins"]) assert.ok(!JSON.stringify(r).includes(value));
  assert.deepEqual(Object.keys(b).sort(),["bands","measured","rows","singleAudience","singleTools","total"]);
  sql.exec("UPDATE reach_minutes SET a='{\"w0\":1}',b='{\"w0\":1}',c='{\"w0\":1}'");
  const legacy=await read("2026-12-24T00:03Z","hours=1");
  assert.equal(legacy.breadth,null);
  assert.equal(legacy.reach.length,5);
  await add(next,addr,"atip");
  const partial=await read("2026-12-24T00:03Z","hours=1");
  assert.equal(partial.breadth.measured,1);
  assert.equal(partial.breadth.singleTools,0);
});

const boundary=Date.parse(compactCounterDay)/60000;
const atMinute=minute=>new Date(minute*60000);

test('one reach write per accepted load, independent masks for browser, reload and automation views',async t=>{
  const {db,sql}=setup(t);
  const add=(ip,clear=true,nav='navigate')=>
    recordReach(db,view('atip'),atMinute(boundary),ip,secret,clear,nav);
  const changes=()=>sql.prepare('SELECT total_changes() AS n').get().n;
  await add(addr);
  const before=changes();
  await Promise.all([add(addr),add(addr,true,'history'),add('192.0.2.18',true,'reload'),
    add('192.0.2.19',false,'reload'),add('192.0.2.20',false,'unknown'),add(addr,true,'unknown')]);
  assert.equal(changes()-before,6);
  for(const table of ['screened_reach_minutes','open_reach_minutes'])
    assert.equal(sql.prepare('SELECT count(*) n FROM '+table).get().n,0);
  const saved=sql.prepare('SELECT * FROM reach_minutes').all();
  assert.equal(saved.length,1);
  assert.equal(saved[0].measured,7);
  assert.doesNotMatch(JSON.stringify(saved),/192\.0\.2\.|test only/);
  for(const col of 'abc'){
    const map=JSON.parse(saved[0][col]);
    assert.deepEqual([map.n,map.clear.n,map.opens.n,map.reloads.n,map.automation.n],[7,5,3,1,2]);
    const words=m=>Object.fromEntries(Object.entries(m).filter(([k])=>/^w\d+$/.test(k)));
    assert.notDeepEqual(words(map.clear),words(map.opens));
    assert.notDeepEqual(words(map),words(map.clear));
  }
  for(const [mode,views,estimate] of [['all',7,4],['clear',5,2],['opens',3,1],['automation',2,2],['reloads',1,1]]){
    const extra={};
    const result=await readReach(db,boundary,boundary+1,boundary+1,[{tool:'atip',views}],secret,extra,mode,15);
    assert.deepEqual(result,[{tool:'atip',measured:views,estimate}]);
    assert.deepEqual([extra.breadth.measured,extra.breadth.total],[views,estimate]);
    assert.deepEqual(extra.minuteTotals,[{minute:boundary,views,tools:1,estimate}]);
    assert.deepEqual(extra.slotTotals,extra.minuteTotals);
    assert.doesNotMatch(JSON.stringify([result,extra]),/192\.0\.2\.|\b(?:slots|offset|bits|spots)\b/);
  }
  // The private scanner and Robot Watch select only root w<number> words.
  const tool='atip', minute=boundary, bits=saved[0]['abc'[Math.floor(minute/1440)%3]];
  const indices=Object.fromEntries(['signals','uses','errors','details','agents','checks','loads','reach']
    .map(name=>[name,new Map()]));
  indices.loads.set(minute,[{tool,minute,views:7,screened:7,flagged:2}]);
  indices.reach.set(minute,[{tool,minute,bits,measured:7}]);
  const incident=incidentSummary({tool,first:minute,last:minute},indices,minute);
  assert.equal(incident.item.estimate,4);
  assert.equal(incident.minutes[0].estimate,4);
  assert.doesNotMatch(JSON.stringify(incident),/\b(?:bits|reloads|opens)\b/);
});

test('legacy and compact estimates deduplicate across UTC dates and never backfill new filters',async t=>{
  const {db,sql}=setup(t);
  const read=async(mode,views,end=boundary+1441)=>{
    const extra={};
    const result=await readReach(db,end-2880,end,end,[{tool:'atip',views}],secret,extra,mode,60);
    return {result,extra};
  };
  for(const minute of [boundary-1,boundary]){
    for(const [clear,nav] of [[true,'navigate'],[true,'reload'],[false,'reload']])
      await recordReach(db,view('atip'),atMinute(minute),addr,secret,clear,nav);
  }
  for(const [mode,views,measured] of [['all',6,6],['clear',4,4],['opens',2,2],['automation',2,1],['reloads',2,1]]){
    const {result,extra}=await read(mode,views);
    assert.deepEqual(result,[{tool:'atip',measured,estimate:1}]);
    assert.deepEqual([extra.breadth.measured,extra.breadth.total],[measured,1]);
    assert.equal(extra.minuteTotals.length,measured===1?1:2);
    if(measured===1)assert.equal(extra.minuteTotals[0].minute,boundary);
  }
  for(const mode of ['automation','reloads']){
    const {result,extra}=await read(mode,1,boundary);
    assert.deepEqual(result,[]);
    assert.equal(extra.breadth,null);
    assert.deepEqual(extra.minuteTotals,[]);
  }
  await read('clear',0,boundary+2881);
  for(const table of ['reach_minutes','screened_reach_minutes','open_reach_minutes'])
    assert.equal(sql.prepare('SELECT count(*) n FROM '+table).get().n,0);
});
