import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {upgradeTraffic} from './traffic-schema.mjs';

const source=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const worker=(await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))).default;
const origin='https://coolcode.ca',owner={Authorization:'Bearer local-fixture'};
const day=86400000,minute=60000;
function setup(t){
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-27T00:00:00Z')});
  t.mock.method(globalThis,'fetch',async()=>Response.json({id:911357}));
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(readFileSync(new URL('../services/cloudflare-visitor/tool-activity.sql',import.meta.url),'utf8'));
  sql.exec(`CREATE TABLE counts(day TEXT,tool TEXT,experiment TEXT,variant TEXT,type TEXT,total INTEGER,
    PRIMARY KEY(day,tool,experiment,variant,type));
    CREATE TABLE reports(status TEXT);
    CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT);
    INSERT INTO salts VALUES('2026-12-27','fixture');
    CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client));`);
  upgradeTraffic(sql);
  const db={
    prepare(query){
      return {args:[],bind(...values){this.args=values;return this;},
        run(){return {results:sql.prepare(query).all(...this.args)};},
        async all(){return this.run();},
        async first(field){const row=sql.prepare(query).get(...this.args);return field?row?.[field]:row;}};
    },async batch(q){return q.map(s=>s.run());}
  };
  const env={DB:db,TOOL_REACH_KEY:'fixture-key'};
  const send=async(tool,address,type='pageview',props={},headers={})=>{
    const req=new Request(origin+'/event',{method:'POST',headers:{Origin:origin,'User-Agent':'Mozilla/5.0 Chrome/127.0',
      'CF-Connecting-IP':address,...headers},body:JSON.stringify({
        tool,type,nav:'navigate',...(type==='pageview'?{actions:true}:{}),...props})});
    const work=[];
    const response=await worker.fetch(req,env,{waitUntil(p){work.push(p)}});
    await Promise.all(work);
    assert.equal(response.status,204);
  };
  const pair=async(tool,address,props={},headers={})=>{
    await send(tool,address,'pageview',props,headers);
    await send(tool,address,'tool-action',props,headers);
  };
  const admin=(path,address=A,change,auth=owner)=>worker.fetch(new Request(origin+'/admin/'+path,{
    headers:{...auth,Origin:origin,'Content-Type':'application/json','CF-Connecting-IP':address},
    ...(change?{method:'POST',body:JSON.stringify(change)}:{})
  }),env);
  const get=async(path,address,change)=>{
    const r=await admin(path,address,change);
    assert.equal(r.status,200,path);
    assert.equal(r.headers.get('cache-control'),'no-store');
    const data=await r.json();
    assert.doesNotMatch(JSON.stringify(data),/192\.0\.2\.|fixture-key|digest|marks|bits/);
    return data;
  };
  const setRule=(address=A,change={action:'current',days:7})=>get('ip-exclusions',address,change);
  const tick=async (advance=day+15*minute)=>{
    t.mock.timers.tick(advance);
    await worker.scheduled({cron:'*/15 * * * *'},env);
  };
  return {sql,send,pair,admin,get,setRule,tick};
}
const A='192.0.2.10',B='192.0.2.11',C='192.0.2.12',marked={ownerTraffic:true};
const first='2026-12-27';
const chart='growth?days=7',tools='growth-tools?days=2',filter='&mine=hide';
const dayIn=(data,id=first)=>data.rows.find(r=>r.day===id);
const toolIn=(data,tool,id)=>dayIn(data,id).tools.find(r=>r.tool===tool);

// The optional overlay changes no published metric. Neither a refresh nor a
// visit to the other report may reduce raw numbers or inflate deductions.
async function comparison(get,path,address=A){
  const raw=await get(path,address);
  const masked=await get(path+filter,address);
  const again=await get(path+filter,address);
  assert.deepEqual(again.rows,masked.rows);
  assert.deepEqual(JSON.parse(JSON.stringify(masked,(key,value)=>key==='mine'?undefined:value)),raw);
  assert.deepEqual(await get(path,address),raw);
  return masked;
}

test('growth overlay is owner only and accepts no address, alternate mode or duplicate switch',async t=>{
  const {admin,get}=setup(t);
  for(const path of [chart,tools]){
    assert.equal((await admin(path+filter,A,undefined,{})).status,401);
    for(const suffix of ['&mine=anything',filter+filter,filter+'&address='+B,filter+'&ip='+C])
      assert.equal((await admin(path+suffix)).status,400,suffix);
    const result=await get(path+filter);
    assert.equal(result.mine.current,false);
    assert.equal(typeof result.mine.retro,'boolean');
    assert.ok(!Object.hasOwn(await get(path),'mine'));
  }
});

test('browser and IP matches count once, keep every allowed event, and preserve neighbouring traffic',async t=>{
  const {get,sql,pair,send,setRule,tick}=setup(t);
  await setRule();
  await pair('namewaves',A,marked); // both tests match
  await pair('namewaves',A); // IP only
  await pair('namewaves',B,marked); // browser only, on another network
  await pair('namewaves',B); // ordinary visitor on the same connection
  await send('atip',C); // no action
  for(const signal of ['DNT','Sec-GPC'])await pair('namewaves',A,marked,{[signal]:'1'});
  await send('namewaves',A,'pageview',{...marked,nav:'reload'});
  await send('namewaves',A,'pageview',{...marked,automated:true});
  const counts=()=>[
    sql.prepare("SELECT sum(total) n FROM counts WHERE type='pageview'").get().n,
    sql.prepare('SELECT sum(total) n FROM traffic_open_days').get().n,
    sql.prepare('SELECT sum(measured) n FROM action_days').get().n
  ];
  assert.deepEqual(counts(),[7,5,4]);
  const live=await comparison(get,chart);
  assert.equal(live.mine.current,true);
  const row=dayIn(live);
  assert.deepEqual([row.opens,row.kept,row.keptActions],[5,5,4]);
  assert.deepEqual([row.mine.opens,row.mine.actions,row.mine.estimated],[3,3,false]);
  await tick();
  const closed=dayIn(await comparison(get,chart));
  assert.deepEqual(closed.mine,row.mine);
  const detailed=await comparison(get,tools);
  assert.deepEqual(toolIn(detailed,'namewaves').mine,{opens:3,actions:3});
  assert.deepEqual(toolIn(detailed,'atip').mine,{opens:0,actions:0});
  assert.deepEqual(counts(),[7,5,4]);
});

test('a marked burst is held out once and a first feature use is independent of a simple press',async t=>{
  const {get,send,pair,tick}=setup(t);
  for(let i=0;i<8;i++)await pair('namewaves',i===0?A:B,i===0?marked:{});
  t.mock.timers.tick(6*minute);
  await pair('namewaves',B);
  await send('businessbench',A,'pageview',{...marked,activity:true});
  await send('businessbench',A,'engaged',marked);
  await send('businessbench',A,'tool-activity',{...marked,used:true,marks:[{id:'industry-search',first:true}]});
  await tick(day+9*minute);
  const row=dayIn(await comparison(get,chart));
  assert.deepEqual([row.opens,row.held,row.kept,row.keptActions],[10,8,2,2]);
  assert.deepEqual([row.mine.opens,row.mine.actions],[1,1]);
  const detail=await comparison(get,tools);
  assert.deepEqual(toolIn(detail,'businessbench').mine,{opens:1,actions:1});
  assert.deepEqual(toolIn(detail,'namewaves').mine,{opens:0,actions:0});
});

test('late actions stay on their own UTC day and exact counts survive expiry of minute detail',async t=>{
  const {get,send,pair,tick,sql}=setup(t);
  await pair('namewaves',B,marked);
  t.mock.timers.tick(day-minute);
  await send('atip',B,'pageview',marked);
  t.mock.timers.tick(minute);
  await send('atip',B,'tool-action',marked);
  await pair('namewaves',C);
  await tick(15*minute);
  await tick(day);
  const detail=await comparison(get,tools);
  assert.deepEqual(toolIn(detail,'atip').mine,{opens:1,actions:0});
  assert.deepEqual(toolIn(detail,'atip','2026-12-28').mine,{opens:0,actions:1});
  const counts=async()=> (await comparison(get,chart+'&through=2026-12-28')).rows
    .map(r=>[r.day,r.kept,r.keptActions,r.mine.opens,r.mine.actions]);
  const expected=[[first,2,1,2,1],['2026-12-28',1,2,0,1]];
  assert.deepEqual(await counts(),expected);
  await tick(9*day);
  assert.equal(sql.prepare('SELECT count(*) n FROM owner_counter_minutes').get().n,0);
  assert.deepEqual(await counts(),expected);
});

test('marking a connection after marking a browser never hides a neighbour on the same tool',async t=>{
  const {get,pair,setRule,tick}=setup(t);
  await pair('namewaves',A,marked);
  t.mock.timers.tick(minute);
  await pair('namewaves',B);
  t.mock.timers.tick(minute);
  await setRule(A);
  t.mock.timers.tick(minute);
  await pair('namewaves',A);
  t.mock.timers.tick(minute);
  await pair('namewaves',B);
  await tick(day+11*minute);
  const row=dayIn(await comparison(get,chart));
  assert.deepEqual([row.kept,row.keptActions],[4,4]);
  assert.deepEqual([row.mine.opens,row.mine.actions],[2,2]);
  assert.deepEqual(toolIn(await comparison(get,tools),'namewaves').mine,{opens:2,actions:2});
});

test('opening from a marked connection after midnight splits the prior day at the rule boundary',async t=>{
  const {get,pair,setRule,tick}=setup(t);
  await pair('namewaves',A);
  t.mock.timers.tick(minute);
  await pair('namewaves',B);
  t.mock.timers.tick(minute);
  // An address entered from another connection can mark new visits.
  // Its older estimates remain unavailable until that connection is used.
  await setRule(C,{action:'add',address:A,days:7});
  await pair('namewaves',A);
  t.mock.timers.tick(minute);
  await pair('namewaves',B);
  await tick(day+12*minute);
  const original=dayIn(await get(chart+filter,C));
  assert.deepEqual([original.mine.opens,original.mine.actions],[1,1]);
  const matching=dayIn(await comparison(get,chart,A));
  assert.deepEqual([matching.kept,matching.keptActions],[4,4]);
  assert.deepEqual([matching.mine.opens,matching.mine.actions],[2,2]);
  assert.deepEqual(toolIn(await comparison(get,tools),'namewaves').mine,{opens:2,actions:2});
});

test('prior estimates use only a matching active connection, survive the week, and preserve sealed figures',async t=>{
  const {get,setRule,sql,pair,send,tick}=setup(t);
  await get('ip-exclusions');
  await pair('namewaves',A);
  await send('namewaves',A);
  await pair('atip',B);
  // Simulate loads before the ownership marker was available.
  sql.exec('DELETE FROM owner_tracking_start');
  await tick();
  const archive=()=>['growth_history','growth_tool_history','ranking_history'].map(table=>
    sql.prepare('SELECT * FROM '+table+' WHERE day=? ORDER BY 1').all(first));
  const saved=archive();
  const raw=dayIn(await get(chart));
  assert.deepEqual([raw.kept,raw.keptActions],[3,2]);
  assert.equal(dayIn(await get(chart+filter)).mine.opens,0);
  await setRule(C,{action:'add',address:A,days:7});
  const different=await get(chart+filter,C);
  assert.equal(different.mine.current,false);
  assert.equal(dayIn(different).mine.opens,0);
  await setRule(A);
  const masked=await comparison(get,chart);
  assert.equal(masked.mine.current,true);
  const row=dayIn(masked);
  assert.deepEqual([row.mine.opens,row.mine.actions,row.mine.estimated],[2,1,true]);
  const detail=await comparison(get,tools);
  assert.deepEqual(toolIn(detail,'namewaves').mine,{opens:2,actions:1});
  assert.deepEqual(toolIn(detail,'atip').mine,{opens:0,actions:0});
  assert.deepEqual(archive(),saved);
  await tick(9*day);
  assert.equal(sql.prepare('SELECT count(*) n FROM review_days WHERE day=?').get(first).n,0);
  const old=await comparison(get,chart+'&through='+first);
  assert.equal(old.mine.current,false);
  assert.deepEqual(dayIn(old).mine,row.mine);
  assert.deepEqual(toolIn(await comparison(get,tools+'&through='+first),'namewaves').mine,{opens:2,actions:1});
  assert.deepEqual(archive(),saved);
});

test('uncovered history is never inferred from an active IP or a missing review',async t=>{
  const {get,sql,setRule,pair,tick}=setup(t);
  await get('ip-exclusions');
  await pair('namewaves',A);
  sql.exec('DELETE FROM owner_tracking_start');
  await tick();
  sql.exec('DELETE FROM review_days');
  await setRule();
  const row=dayIn(await comparison(get,chart));
  assert.equal(row.kept,1);
  assert.equal(row.keptActions,1);
  assert.deepEqual([row.mine.opens,row.mine.actions],[0,0]);
  assert.ok(row.mine.uncovered>0);
});

test('historical matches leave ambiguous repeats in place and never import a connection twice',async t=>{
  const {get,sql,setRule,pair,tick}=setup(t);
  await get('ip-exclusions');
  // Seven opens from two networks in one minute. Only one open per
  // connection can be estimated without guessing who made the repeats.
  for(const address of [A,B,A,B,A,B,B])await pair('namewaves',address);
  sql.exec('DELETE FROM owner_tracking_start');
  await tick();
  await setRule(A);
  const masked=dayIn(await comparison(get,chart));
  assert.deepEqual([masked.kept,masked.keptActions],[7,7]);
  assert.deepEqual([masked.mine.opens,masked.mine.actions,masked.mine.uncovered],[1,1,5]);
  await setRule(A);
  assert.deepEqual(dayIn(await get(chart+filter,A)).mine,masked.mine);
  await setRule(B);
  const both=dayIn(await comparison(get,chart,B));
  assert.deepEqual([both.mine.opens,both.mine.actions,both.mine.uncovered],[2,2,5]);
  assert.deepEqual(toolIn(await comparison(get,tools,A),'namewaves').mine,{opens:2,actions:2});
});

test('separate minutes resolve owner repeats, with independent coverage for partially measured tools',async t=>{
  const {get,sql,setRule,send,pair,tick}=setup(t);
  await get('ip-exclusions');
  await send('atip',A);
  for(const connection of [A,A,B,C,A]){
    await pair('namewaves',connection);
    t.mock.timers.tick(minute);
  }
  await send('atip',B);
  sql.exec(`DELETE FROM owner_tracking_start;
    DELETE FROM review_marks WHERE tool='atip' AND minute=(
      SELECT min(minute) FROM review_marks WHERE tool='atip')`);
  await tick(day+10*minute);
  const {rules:[firstRule]}=await setRule(A);
  const one=dayIn(await comparison(get,chart));
  assert.deepEqual([one.kept,one.keptActions],[7,5]);
  assert.deepEqual([one.mine.opens,one.mine.actions,one.mine.uncovered],[3,3,1]);
  const detail=await comparison(get,tools);
  assert.deepEqual(toolIn(detail,'namewaves').mine,{opens:3,actions:3});
  assert.deepEqual(toolIn(detail,'atip').mine,{opens:0,actions:0});
  await setRule(A,{action:'remove',id:firstRule.id});
  const inactive=await get(chart+filter,A);
  assert.equal(inactive.mine.current,false);
  assert.deepEqual(dayIn(inactive).mine,one.mine);
  await setRule(B);
  const two=dayIn(await comparison(get,chart,B));
  assert.deepEqual([two.mine.opens,two.mine.actions,two.mine.uncovered],[5,4,1]);
  const other=await comparison(get,tools,B);
  assert.deepEqual(toolIn(other,'namewaves').mine,{opens:4,actions:4});
  assert.deepEqual(toolIn(other,'atip').mine,{opens:1,actions:0});
  const outsider=await get(chart+filter,C);
  assert.equal(outsider.mine.current,false);
  assert.deepEqual(dayIn(outsider).mine,two.mine);
});
