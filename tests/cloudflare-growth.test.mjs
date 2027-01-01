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
  const send=async(tool,num,type='pageview',props={})=>{
    const req=new Request(origin+'/event',{method:'POST',headers:{Origin:origin,'User-Agent':'Mozilla/5.0 Chrome/127.0',
      'CF-Connecting-IP':'192.0.2.'+num},body:JSON.stringify({
        tool,type,nav:'navigate',...(type==='pageview'?{actions:true}:{}),...props})});
    const work=[];
    const result=await worker.fetch(req,env,{waitUntil(p){work.push(p)}});
    await Promise.all(work);
    assert.equal(result.status,204);
  };
  const read=(query='days=7',headers=owner)=>worker.fetch(new Request(origin+'/admin/growth?'+query,{headers}),env);
  const byTool=(query='days=4',headers=owner)=>worker.fetch(new Request(origin+'/admin/growth-tools?'+query,{headers}),env);
  const rows=async query=>{
    const response=await read(query);
    assert.equal(response.status,200);
    assert.equal(response.headers.get('cache-control'),'no-store');
    return (await response.json()).rows;
  };
  return {sql,send,read,byTool,rows,tick:()=>worker.scheduled({cron:'*/15 * * * *'},env)};
}

test('growth history is private, bounded, date-paged and empty until observation',async t=>{
  const {read,rows}=setup(t);
  assert.equal((await read('days=7',{})).status,401);
  for(const query of ['days=0','days=366','days=1&days=2','days=5&traffic=all','through=2026-12-28',
    'through=2026-02-30','through=2026-12-27&through=2026-12-27'])assert.equal((await read(query)).status,400);
  assert.deepEqual(await rows('days=365'),[]);
});

test('daily action reach merges across tools outside the burst, then only scalar counts survive',async t=>{
  const {sql,send,rows,tick}=setup(t);
  for(const [tool,num] of [['namewaves',1],['namewaves',2],['atip',2],['atip',2]]){
    await send(tool,num);
    await send(tool,num,'tool-action');
  }
  // Same network address can be both inside and outside a flagged burst.
  t.mock.timers.tick(6*minute);
  for(let i=1;i<=8;i++){
    await send('namewaves',i);
    await send('namewaves',i,'tool-action');
  }
  await send('namewaves',9,'pageview',{automated:true});
  await send('namewaves',10,'pageview',{nav:'reload'});
  const expected={day:'2026-12-27',current:true,rule:'distributed',distributed:0,partial:false,opens:12,held:8,kept:4,
    actionOpens:12,actionSignals:12,actionPartial:false,keptActions:4,actionTools:2,actionIps:2};
  assert.deepEqual(await rows('days=1'),[expected]);
  t.mock.timers.tick(day-6*minute);
  await tick();
  assert.equal((await rows('through=2026-12-27'))[0].partial,true);
  assert.equal(sql.prepare('SELECT count(*) n FROM growth_history').get().n,0);
  t.mock.timers.tick(15*minute);await tick();
  const closed={...expected,current:false};
  assert.deepEqual(await rows('through=2026-12-27'),[closed]);
  await send('atip',2);
  assert.equal((await rows('days=1'))[0].actionIps,0);
  await send('atip',2,'tool-action');
  assert.equal((await rows('days=1'))[0].actionIps,1);
  t.mock.timers.tick(9*day);await tick();
  assert.equal(sql.prepare('SELECT count(*) n FROM action_reach_minutes').get().n,0);
  assert.equal(sql.prepare("SELECT count(*) n FROM review_days WHERE day='2026-12-27'").get().n,0);
  assert.deepEqual(await rows('through=2026-12-27'),[closed]);
  assert.doesNotMatch(JSON.stringify(sql.prepare('SELECT * FROM growth_history').all()),/192\.0\.2|fixture|namewaves|atip|bits|marks|browser|asn/);
});

test('earlier sealed totals keep their rule and do not invent daily site-wide IP estimates',async t=>{
  const {sql,send,rows,tick}=setup(t);
  await send('namewaves',1);await send('namewaves',1,'tool-action');
  await send('atip',2,'pageview',{actions:false});
  sql.exec("UPDATE action_reach_minutes SET a=json_remove(a,'$.growth')");
  const [live]=await rows('days=1');
  assert.equal(live.actionIps,null);
  assert.equal(live.actionTools,1);
  assert.equal(live.actionPartial,true);
  t.mock.timers.tick(day+15*minute);await tick();
  const original=sql.prepare("SELECT * FROM ranking_history").all();
  // Simulate an older, sealed UTC date without a rule version.
  sql.exec(`DELETE FROM growth_history;
    UPDATE review_days SET counts=json_remove(counts,'$.rule') WHERE day='2026-12-27'`);
  await tick();
  const old=(await rows('through=2026-12-27'))[0];
  assert.equal(old.rule,'original');
  assert.equal(old.actionIps,null);
  assert.equal(old.actionTools,1);
  assert.equal(old.kept,2);
  assert.deepEqual(sql.prepare("SELECT * FROM ranking_history").all(),original);
  sql.exec("UPDATE review_days SET counts='{}'");
  await tick();
  assert.deepEqual(await rows('through=2026-12-27'),[old]);
});

test('gaps in diagnostics leave filtered opens intact without treating them as reviewed',async t=>{
  const {sql,send,rows}=setup(t);
  await send('atip',1);
  sql.exec('DELETE FROM detail_minutes');
  const [row]=await rows('days=1');
  assert.equal(row.opens,1);
  assert.equal(row.partial,true);
  for(const field of ['held','kept','keptActions','actionIps','actionTools'])assert.equal(row[field],null);
});

test('a burst spanning midnight is evaluated together and counted in each UTC day only once',async t=>{
  const {send,rows,tick}=setup(t);
  t.mock.timers.tick(day-minute);
  for(let group=0;group<2;group++){
    for(let i=1;i<=4;i++){
      await send('namewaves',i);
      await send('namewaves',i,'tool-action');
    }
    t.mock.timers.tick(minute);
  }
  t.mock.timers.tick(14*minute);
  await tick();
  const result=await rows('days=2');
  assert.deepEqual(result.map(r=>[r.day,r.current,r.opens,r.held,r.kept,r.actionSignals,r.keptActions,r.actionIps,r.actionTools]),
    [['2026-12-27',false,4,4,0,4,0,0,0],['2026-12-28',true,4,4,0,4,0,0,0]]);
  await send('namewaves',1);
  await send('namewaves',1,'tool-action');
  const today=(await rows('days=1'))[0];
  assert.deepEqual([today.held,today.kept,today.actionIps,today.actionTools],[4,1,1,1]);
});

test('an unsupported open has no action coverage, and a later measured zero is distinct',async t=>{
  const {send,rows}=setup(t);
  await send('namewaves',1,'pageview',{actions:false});
  const [waiting]=await rows('days=1');
  assert.equal(waiting.actionPartial,true);
  assert.equal(waiting.opens,1);
  for(const field of ['actionSignals','actionOpens','keptActions','actionTools','actionIps'])assert.equal(waiting[field],null);
  await send('namewaves',2);
  const [observed]=await rows('days=1');
  assert.equal(observed.actionPartial,true);
  assert.equal(observed.actionOpens,1);
  assert.equal(observed.opens,2);
  for(const field of ['actionSignals','keptActions','actionTools','actionIps'])assert.equal(observed[field],0);
});

test('growth by tool is private, paged by closed UTC dates and leaves gaps intact',async t=>{
  const {byTool,send,tick,sql}=setup(t);
  assert.equal((await byTool('',{})).status,401);
  assert.equal((await byTool('',{...owner,Origin:'https://example.org'})).status,403);
  for(const query of ['days=0','days=731','days=1&days=2','days=1&traffic=all','through=2026-12-27',
    'through=2026-02-30','through=2026-12-26&through=2026-12-26'])
    assert.equal((await byTool(query)).status,400);
  const initial=await byTool('days=730');
  assert.equal(initial.headers.get('cache-control'),'no-store');
  const {through,days,rows}=await initial.json();
  assert.deepEqual([through,days,rows],['2026-12-26',730,[]]);
  await send('namewaves',1);
  sql.exec('DELETE FROM detail_minutes');
  t.mock.timers.tick(day+15*minute);await tick();
  assert.deepEqual((await (await byTool()).json()).rows,[]);
  assert.equal(sql.prepare('SELECT count(*) n FROM growth_tool_history').get().n,0);
});

test('tool archive keeps burst and coverage counts, including late actions, after review maps expire',async t=>{
  const {byTool,send,tick,sql}=setup(t);
  for(let i=1;i<=8;i++){
    await send('namewaves',i);
    await send('namewaves',i,'tool-action');
  }
  await send('atip',9,'pageview',{actions:false});
  await send('skinparade',10,'pageview',{nav:'reload'});
  t.mock.timers.tick(day-minute);
  await send('domainsales',11);
  t.mock.timers.tick(minute);
  await tick();
  const read=async()=> (await (await byTool('days=2&through=2026-12-28')).json()).rows;
  assert.deepEqual((await (await byTool()).json()).rows,[]);
  await send('domainsales',11,'tool-action');
  t.mock.timers.tick(15*minute);await tick();
  await send('atip',12);await send('atip',12,'tool-action');
  t.mock.timers.tick(day);await tick();
  const result=await read();
  assert.deepEqual(result.map(r=>[r.day,r.rule,r.actionComplete]),[
    ['2026-12-27','distributed',true],['2026-12-28','distributed',true]]);
  const tools=r=>r.tools.slice().sort((a,b)=>a.tool.localeCompare(b.tool));
  assert.deepEqual(tools(result[0]),[
    {tool:'atip',opens:1,held:0,distributed:0,kept:1,actionOpens:0,keptActions:null},
    {tool:'domainsales',opens:1,held:0,distributed:0,kept:1,actionOpens:1,keptActions:0},
    {tool:'namewaves',opens:8,held:8,distributed:0,kept:0,actionOpens:8,keptActions:0}
  ]);
  assert.deepEqual(tools(result[1]),[
    {tool:'atip',opens:1,held:0,distributed:0,kept:1,actionOpens:1,keptActions:1},
    {tool:'domainsales',opens:0,held:0,distributed:0,kept:0,actionOpens:0,keptActions:1}
  ]);
  t.mock.timers.tick(9*day);await tick();
  assert.equal(sql.prepare("SELECT count(*) n FROM review_days WHERE day<='2026-12-28'").get().n,0);
  assert.deepEqual(await read(),result);
  const archive=sql.prepare("SELECT summary FROM growth_tool_history WHERE day<='2026-12-28' ORDER BY day").all();
  assert.deepEqual(archive.map(r=>JSON.parse(r.summary)),result);
  assert.doesNotMatch(JSON.stringify(archive),/192\.0\.2|fixture|marks|bits|minute|browser|asn|estimate|addr/i);
});

test('older sealed days backfill once without rewriting totals or filling in incomplete actions',async t=>{
  const {byTool,send,tick,sql}=setup(t);
  await send('atip',1,'pageview',{actions:false});
  t.mock.timers.tick(59*minute);
  await send('namewaves',2);
  await send('namewaves',2,'tool-action');
  sql.exec('DELETE FROM review_marks');
  t.mock.timers.tick(day-44*minute);await tick();
  // Previous version: original burst review and site-wide history only.
  sql.exec(`DROP TABLE growth_tool_history;
    UPDATE review_days SET counts=json_remove(counts,'$.rule');
    UPDATE growth_history SET summary=json_set(summary,'$.rule','original')`);
  const history=()=>sql.prepare('SELECT * FROM growth_history').all();
  const previous=history();
  const read=async()=> (await (await byTool('days=1')).json()).rows;
  const [row]=await read();
  assert.equal(row.rule,'original');
  assert.equal(row.actionComplete,false);
  assert.equal(row.tools.find(r=>r.tool==='namewaves').actionOpens,1);
  assert.ok(row.tools.every(r=>r.keptActions===null));
  assert.equal(sql.prepare('SELECT count(*) n FROM growth_tool_history').get().n,0);
  await tick();
  assert.equal(sql.prepare('SELECT count(*) n FROM growth_tool_history').get().n,1);
  sql.exec("UPDATE review_days SET counts='{}'");
  await tick();
  assert.deepEqual(await read(),[row]);
  assert.deepEqual(history(),previous);
});

test('cross-tool distribution separates repeated silent opens and publishes only a sealed delayed case',async t=>{
  const {sql,send,rows,tick,byTool}=setup(t);
  const tools=['namewaves','atip','domainsales'];
  for(let i=0;i<30;i++){
    for(const [j,tool] of tools.entries())await send(tool,3*i+j+1);
    t.mock.timers.tick(minute);
  }
  const beginning=Date.parse('2026-12-27T00:00:00Z')/minute;
  const assign=sql.prepare("UPDATE detail_minutes SET asn=1000+(minute-?)*3+? WHERE tool=?");
  for(const [j,tool] of tools.entries())assign.run(beginning,j,tool);
  const totals=()=>sql.prepare("SELECT sum(total) AS n FROM counts WHERE type='pageview'").get().n;
  const check=async()=> (await rows('days=1&through=2026-12-27'))[0];
  const live=await check();
  assert.equal(totals(),90);
  assert.deepEqual([live.opens,live.distributed,live.held,live.kept],[90,90,90,0]);
  sql.exec('UPDATE detail_minutes SET asn=99');
  assert.equal((await check()).kept,90);
  for(const [j,tool] of tools.entries())assign.run(beginning,j,tool);
  sql.exec("UPDATE detail_minutes SET browser='Safari' WHERE tool='atip'");
  assert.equal((await check()).kept,90);
  sql.exec("UPDATE detail_minutes SET browser='Chrome'");
  // A real interaction protects its tool around the signal, even without a press.
  t.mock.timers.tick(minute);
  await send('domainsales',90,'tool-action');
  const after=await check();
  assert.deepEqual([after.distributed,after.kept,after.keptActions,after.actionIps],[88,2,1,1]);
  await tick();
  const snapshot=()=>sql.prepare('SELECT * FROM distributed_reviews WHERE day=?').get('2026-12-27');
  const provisional=snapshot();
  assert.equal(provisional.sealed,0);
  assert.equal(JSON.parse(provisional.evidence).opens,88);
  t.mock.timers.tick(15*minute);await tick();
  assert.deepEqual(snapshot(),provisional);
  sql.exec("INSERT OR REPLACE INTO d1_budget_days(day,mode) VALUES('2026-12-27','low')");
  t.mock.timers.tick(60*minute);await tick();
  assert.deepEqual(snapshot(),provisional);
  t.mock.timers.tick(day-91*minute);await tick();
  assert.equal(snapshot().sealed,1);
  assert.equal((await check()).kept,2);
  assert.equal((await (await byTool()).json()).rows[0].tools.reduce((n,r)=>n+r.distributed,0),88);
  const DB={prepare(q){return {bind(...args){return {all:async()=>({results:sql.prepare(q).all(...args)})}}}}};
  const feed=async()=> (await worker.fetch(new Request(origin+'/public/distributed-cases'),{DB})).json();
  assert.deepEqual(await feed(),{version:1,cases:[]});
  t.mock.timers.tick(day);
  const cases=(await feed()).cases;
  assert.equal(cases.length,1);
  assert.equal(cases[0].opens,88);
  assert.equal(cases[0].bins.length,24);
  assert.doesNotMatch(JSON.stringify(cases),/timeline|browser|marks|actionIps|Chrome|192\.0\.2|asn/i);
  assert.equal(totals(),90);
});

test('replay checks the previous complete revised date once and preserves original growth totals',async t=>{
  const {sql,send,rows,tick,byTool}=setup(t);
  const first=Date.parse('2026-12-27T00:00Z')/minute;
  const tools=['atip','namewaves','domainsales'];
  for(let i=0;i<25;i++){
    for(const [j,tool] of tools.entries())await send(tool,i*3+j+1);
    t.mock.timers.tick(minute);
  }
  // The old short-only version kept all 75. Supply the original network
  // evidence before running the upgrade against that archived date.
  t.mock.timers.tick(day-10*minute);await tick();
  const archive=()=>sql.prepare('SELECT summary FROM growth_history ORDER BY day LIMIT 1').get().summary;
  sql.exec(`UPDATE growth_history SET summary=json_remove(json_set(summary,'$.rule','revised'),'$.distributed');
    UPDATE growth_tool_history SET summary=json_set(summary,'$.rule','revised');
    DELETE FROM distributed_reviews`);
  const original=archive();
  for(const [i,name] of tools.entries())sql.prepare('UPDATE detail_minutes SET asn=100+(minute-?)*3+? WHERE tool=?').run(first,i,name);
  await tick();await tick();
  const [result]=await rows('days=1&through=2026-12-27');
  assert.deepEqual([result.rule,result.opens,result.held,result.distributed,result.kept],['distributed',75,75,75,0]);
  assert.equal(archive(),original);
  const toolRows=await (await byTool('days=1')).json();
  assert.equal(toolRows.rows[0].tools.every(r=>r.distributed===25&&r.kept===0),true);
  assert.equal(sql.prepare('SELECT count(*) n FROM distributed_reviews WHERE overlay=1').get().n,1);
});

test('publication withholds small bins and second bins needed to prevent differencing',async()=>{
  const module=await import('data:text/javascript;base64,'+Buffer.from(source+'\nexport {releasedDistributedCase};').toString('base64'));
  const start=Date.parse('2026-12-31T00:00Z')/minute;
  const row=module.releasedDistributedCase({day:'2026-12-31',opens:100,networks:45,
    tools:[{tool:'atip',opens:80},{tool:'namewaves',opens:17},{tool:'site',opens:3}],
    timeline:[[start,80],[start+60,17],[start+120,3]]});
  assert.deepEqual(row.bins.slice(0,4),[80,null,null,0]);
  assert.deepEqual(row.tools,[{tool:'atip',opens:80}]);
});

test('reviewed counter includes a distributed homepage, preserves original site and tool counts and pauses safely',async t=>{
  const {sql,send,tick,rows}=setup(t);
  const start=Date.now()/minute,home='aaaaaaaaaaaaaaaa',topic='bbbbbbbbbbbbbbbb';
  for(let i=0;i<25;i++){
    for(const [j,tool] of ['namewaves','domainsales','atip','site'].entries())await send(tool,4*i+j+1);
    t.mock.timers.tick(minute);
  }
  // Fixture site IDs replace the unrelated mock response for the page registry.
  sql.prepare("UPDATE counts SET experiment=? WHERE tool='site'").run(home);
  sql.prepare("UPDATE count_minutes SET experiment=? WHERE tool='site'").run(home);
  sql.prepare("UPDATE detail_minutes SET asn=500+(minute-?)*5+length(tool)").run(start);
  const add=async(page,n,first)=>{
    for(let i=0;i<n;i++)await send('site',first+i);
    sql.prepare("UPDATE counts SET experiment=? WHERE tool='site' AND experiment=''").run(page);
    sql.prepare("UPDATE count_minutes SET experiment=? WHERE tool='site' AND experiment=''").run(page);
  };
  // A separate topic can share the family and a minute without being swept up.
  await add(topic,2,110);
  sql.exec("UPDATE detail_minutes SET asn=700 WHERE tool='site' AND asn=0");
  t.mock.timers.tick(10*minute);
  await add('cccccccccccccccc',8,120);
  sql.exec("UPDATE detail_minutes SET asn=701 WHERE tool='site' AND asn=0");
  t.mock.timers.tick(10*minute);
  await tick();
  const snap=()=>sql.prepare('SELECT * FROM counter_snapshot').get();
  const original=snap();
  assert.deepEqual([original.eligible,original.toolShort,original.toolDistributed,original.siteShort,
    original.siteDistributed,original.kept],[110,0,75,8,25,2]);
  assert.equal((await rows('days=1'))[0].held,75);
  assert.equal(sql.prepare('SELECT sum(total) n FROM traffic_open_days').get().n,110);
  assert.equal(sql.prepare("SELECT sum(total) n FROM counts WHERE type='pageview'").get().n,110);
  await tick();
  assert.deepEqual(snap(),original);
  sql.exec("INSERT OR REPLACE INTO d1_budget_days(day,mode) VALUES('2026-12-27','reserve')");
  t.mock.timers.tick(60*minute);
  await send('namewaves',170);await tick();
  assert.deepEqual(snap(),original);
  t.mock.timers.tick(day-90*minute);
  await tick();
  assert.equal(snap().kept,3);
  assert.equal(snap().eligible,111);
  assert.equal(snap().last,'2026-12-27'); // quiet morning, previous coverage still valid
  assert.equal(sql.prepare("SELECT sealed FROM counter_days WHERE day='2026-12-27'").get().sealed,1);
  t.mock.timers.tick(3*day);
  await tick();
  assert.equal(snap().kept,3);
  assert.equal(snap().siteDistributed,25);
  assert.equal(snap().toolDistributed,75);
});

test('D1-only deployments still review provisional counts hourly',async t=>{
  const {sql,send,tick}=setup(t);
  const snapshot=()=>sql.prepare('SELECT checked,eligible FROM counter_snapshot').get();
  await send('namewaves',1);
  t.mock.timers.tick(15*minute);
  await tick();
  const first=snapshot();
  assert.equal(first.eligible,1);
  await send('atip',2);
  t.mock.timers.tick(15*minute);
  await tick();
  assert.deepEqual(snapshot(),first);
  t.mock.timers.tick(30*minute);
  await tick();
  assert.equal(snapshot().eligible,2);
});

test('historical deductions require a complete saved review and each older opening is counted once',async t=>{
  const {sql,send,tick}=setup(t);
  await send('namewaves',1);
  t.mock.timers.tick(15*minute);
  await tick();
  sql.exec(`DELETE FROM counter_days;DELETE FROM counter_snapshot;
    INSERT INTO open_days VALUES('2026-12-24','site','',15,15,0,0),('2026-12-25','atip','',25,25,0,0);
    INSERT INTO growth_history VALUES('2026-12-25','{"day":"2026-12-25","opens":25,"held":12,"kept":13,"partial":false}'),
      ('2026-12-24','{"day":"2026-12-24","opens":12,"held":12,"kept":0,"partial":false}');`);
  await tick();
  const snapshot=()=>sql.prepare('SELECT * FROM counter_snapshot').get();
  assert.deepEqual([snapshot().first,snapshot().eligible,snapshot().toolShort,snapshot().kept],
    ['2026-12-24',41,12,29]);
  t.mock.timers.tick(60*minute);await tick();
  assert.equal(snapshot().kept,29);
  assert.equal(sql.prepare("SELECT sum(total) n FROM open_days").get().n,40);
});

test('site checks keep mixed, unidentified, mismatched and unrelated traffic and never double deduct',async()=>{
  const {siteCounterReview}=await import('data:text/javascript;base64,'+Buffer.from(source+
    '\nexport {siteCounterReview}').toString('base64'));
  const day='2030-01-10',start=Date.parse(day)/60000;
  const page='aaaaaaaaaaaaaaaa',second='bbbbbbbbbbbbbbbb';
  const pages=[],site=[],times=new Map();
  for(let i=0;i<23;i++){
    const minute=start+i;
    times.set(minute,{browser:'Chrome'});
    pages.push({page,minute,views:i===1?8:1});
    site.push({minute,views:i===1?8:1,browser:'Chrome',networks:JSON.stringify([10+i]),nav:'navigate',reason:'clear'});
  }
  const review=new Map([['tool',{distributed:new Set(times.keys()),times}]]);
  const result=()=>siteCounterReview({site,pages,review},day,30);
  assert.deepEqual(result(),{siteShort:11,siteDistributed:19});
  assert.equal(siteCounterReview({site,pages,review},day,31),null);
  pages[1].page=second;
  assert.deepEqual(result(),{siteShort:8,siteDistributed:22});
  site[1].browser=null;site[5].networks='[0]';site[6].views=12;pages[7].page='';
  assert.deepEqual(result(),{siteShort:0,siteDistributed:19});
  for(const r of site)r.networks='[77]';
  assert.deepEqual(result(),{siteShort:0,siteDistributed:0});
  for(const [i,r] of site.entries()){r.networks=JSON.stringify([10+i]);r.browser='Safari';}
  pages[1].page='';
  assert.deepEqual(result(),{siteShort:0,siteDistributed:0});
  // A sustained crawl across multiple site pages qualifies independently.
  site.length=pages.length=0;
  review.clear();
  for(let i=0;i<75;i++){
    const minute=start+i;
    pages.push({page:[page,second,'cccccccccccccccc'][i%3],minute,views:1});
    site.push({minute,views:1,browser:'Chrome',networks:JSON.stringify([i+100]),nav:'navigate',reason:'clear'});
  }
  assert.deepEqual(siteCounterReview({pages,site,review},day,75),{siteShort:0,siteDistributed:75});
  for(const e of pages)e.page=page;
  assert.deepEqual(siteCounterReview({pages,site,review},day,75),{siteShort:0,siteDistributed:0});
});
