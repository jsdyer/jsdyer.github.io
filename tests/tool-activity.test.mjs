import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {recorder} from '../assets/activity-tracker.mjs';
import {activityReport,completions} from '../admin/drawer-tool-activity.mjs';
import {upgradeTraffic} from './traffic-schema.mjs';

const load=file=>readFileSync(new URL('../'+file,import.meta.url),'utf8');
const registries=['commercial','explorers'].map(group=>JSON.parse(load('assets/activity-'+group+'.json')));
const tools=Object.assign({},...registries);
const source=name=>load('services/cloudflare-visitor/'+name);
const worker=(await import('data:text/javascript;base64,'+Buffer.from(source('worker.js')).toString('base64'))).default;
const host='https://coolcode.ca',owner={Authorization:'Bearer local-fixture'};
function setup(t) {
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-27T01:00:00Z')});
  t.mock.method(globalThis,'fetch',async url=>{
    assert.equal(String(url),'https://api.github.com/user');
    return Response.json({id:911357});
  });
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(source('tool-activity.sql')+source('tool-activity.sql'));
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
  const env={DB:db,TOOL_REACH_KEY:'test-only'};
  const postEvent=async (data,headers={},asn)=>{
    const req=new Request(host+'/event',{method:'POST',headers:{Origin:host,'User-Agent':'Mozilla/5.0 Chrome/127.0',
      'CF-Connecting-IP':'192.0.2.56',...headers},body:JSON.stringify(data)});
    if(asn!==undefined)Object.defineProperty(req,'cf',{value:{asn}});
    const work=[];
    const response=await worker.fetch(req,env,{waitUntil(p){work.push(p)}});
    await Promise.all(work);
    return response;
  };
  const send=async (...args)=>(await postEvent(...args)).status;
  const read=(query='?days=7',headers=owner)=>worker.fetch(new Request(host+'/admin/tool-activity'+query,{headers}),env);
  const stats=async (query='hours=48&traffic=opens',headers=owner)=>{
    const response=await worker.fetch(new Request(host+'/admin/stats?'+query,{headers}),env);
    assert.equal(response.status,headers.Authorization?200:401);
    assert.equal(response.headers.get('cache-control'),'no-store');
    return response.json();
  };
  const history=(query,headers=owner)=>worker.fetch(new Request(host+'/admin/ranking-history?'+query,{headers}),env);
  const tick=()=>worker.scheduled({cron:'*/15 * * * *'},env);
  const referrals=(query='?days=7',headers=owner)=>worker.fetch(new Request(host+'/admin/search-referrals'+query,{headers}),env);
  const rules=(change,headers={},auth=owner)=>worker.fetch(new Request(host+'/admin/ip-exclusions',{
    headers:{Origin:host,...auth,'Content-Type':'application/json','CF-Connecting-IP':'192.0.2.56',...headers},
    ...(change?{method:'POST',body:JSON.stringify(change)}:{})}),env);
  return {send,read,sql,stats,history,tick,postEvent,referrals,rules};
}

test('one accepted open per tool across all six panels, zero additional pageviews or engagement events',async t=>{
  const {send,read,sql}=setup(t);
  const initial=await (await read()).json();
  assert.equal(initial.availableFrom,null);
  assert.equal(initial.tools.length,6);
  const tables=['counts','count_minutes','traffic_open_days','traffic_open_minutes','traffic_screened_days',
    'traffic_screened_minutes','use_days','use_minutes'];
  const snapshot=()=>tables.map(name=>sql.prepare('SELECT * FROM '+name+' ORDER BY tool').all());
  for(const [tool,{features}] of Object.entries(tools)){
    const stream=[];
    const track=recorder(features,batch=>stream.push({type:'tool-activity',tool,nav:'navigate',...batch}),()=>true);
    for(const [id,spec] of Object.entries(features)){
      const choice=Object.keys(spec.choices||{})[0];
      if(spec.finishes)track(spec.finishes);
      track(id,choice);
      track(id,choice);
    }
    await Promise.resolve();
    assert.equal(await send({tool,type:'pageview',nav:'navigate',activity:true}),204);
    assert.equal(await send({tool,type:'engaged',nav:'navigate'}),204);
    const before=snapshot();
    for(const e of stream) {
      assert.ok(JSON.stringify(e).length<=1000);
      assert.equal(await send(e),204);
    }
    assert.deepEqual(snapshot(),before);
  }
  for(const table of tables){
    const key=table.startsWith('use_')?'views':'total';
    assert.equal(sql.prepare('SELECT SUM('+key+') AS n FROM '+table).get().n,6,table);
  }
  for(const days of [7,30,90,365]){
    const response=await read('?days='+days);
    assert.equal(response.status,200);
    assert.equal(response.headers.get('cache-control'),'no-store');
    const model=activityReport(await response.json(),days);
    assert.equal(model.availableFrom,'2026-12-27');
    for(const tool of model.tools) {
      assert.deepEqual([tool.opens,tool.uses],[1,1]);
      assert.ok(tool.features.every(row=>row.count===1));
      assert.ok(tool.features.some(row=>row.choices.length===1));
    }
    assert.ok(completions(model.tools).every(pair=>pair.rate===1));
  }
  sql.exec("INSERT INTO tool_activity_daily VALUES('2026-12-15','robotwatch','use','','',2)");
  for(const [days,uses] of [[7,1],[30,3]]){
    const data=await (await read('?days='+days)).json();
    assert.equal(data.tools.find(t=>t.id==='robotwatch').uses,uses);
  }
});

test('fixed keys only, separate rate bucket, owner-only aggregates and exclusions',async t=>{
  const {send,read,sql}=setup(t);
  const action={type:'tool-activity',tool:'businessbench',nav:'navigate',used:true,
    marks:[{id:'region',first:true,choice:'bc'}]};
  for(const query of ['?days=0','?days=8','?days=7&days=365'])assert.equal((await read(query)).status,400);
  assert.equal((await read('',{})).status,401);
  assert.equal((await read('',{...owner,Origin:'https://example.org'})).status,403);
  assert.equal(await send(action,{Origin:'https://example.org'}),403);
  for(const change of [{query:'text'},{tool:'site'},{tool:'constructor'},{tool:'unrelated'},
    {marks:[]},{marks:[{id:'region',first:true,choice:'raw text'}]},{marks:[{id:'region',first:true,choice:'constructor'}]},
    {marks:[{id:'region',first:true,value:12345}]},{marks:[{id:'modem',first:true}]},
    {marks:[{id:'constructor',first:true}]},{marks:[...action.marks,...action.marks]},
    {marks:[{id:'region',choice:'bc'}]},{marks:[{}]}])
    assert.equal(await send({...action,...change}),400);
  for(const headers of [{'DNT':'1'},{'Sec-GPC':'1'},{'User-Agent':'Googlebot/2.1'}])
    assert.equal(await send(action,headers),204);
  for(const change of [{nav:'unknown'},{nav:'reload'},{automated:true}])
    assert.equal(await send({...action,...change}),204);
  for(const data of [{nav:'reload'},{nav:'unknown'},{nav:'navigate',automated:true},{nav:'navigate',activity:false}])
    assert.equal(await send({type:'pageview',tool:action.tool,activity:true,...data}),204);
  assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM tool_activity_daily').get().n,0);
  assert.equal(await send(action),204);
  assert.equal(sql.prepare("SELECT sum(hits) AS n FROM event_limits WHERE kind='tool-activity'").get().n,1);
  assert.equal(sql.prepare("SELECT sum(total) AS n FROM counts WHERE type='pageview'").get().n,4);
});

test('ignore defaults, duplicates, invalid choices, premature completions and opt-outs',async()=>{
  const writes=[];
  let active=true;
  const track=recorder(tools.businessbench.features,data=>writes.push(data),()=>active);
  track('margin-done');track('region','bogus');track('bogus');track('toString');
  track('region','bc');track('region','bc');track('region','on');
  await Promise.resolve();
  track('region','bc');track('margin-start');track('margin-done');track('margin-start');
  await Promise.resolve();
  track('lease-start');active=false;
  await Promise.resolve();
  assert.deepEqual(writes,[{used:true,marks:[{id:'region',first:true,choice:'bc'},{id:'region',choice:'on'}]},
    {marks:[{id:'margin-start',first:true},{id:'margin-done',first:true}]}]);
});

test('recent action IPs merge a whole window across UTC dates and never inflate pageviews',async t=>{
  const {send,stats,sql}=setup(t);
  const tool='namewaves',nav='navigate',open={type:'pageview',tool,nav,actions:true};
  const action={type:'tool-action',tool,nav};
  const first=new Date().toISOString();
  const minute=60000;
  assert.equal((await stats()).actionReachBegan,null);
  assert.equal(await send(open),204);
  assert.equal(await send(action),204);
  assert.deepEqual((await stats()).actionReach,[]); // exclude the running minute
  t.mock.timers.tick(23*60*minute);
  assert.equal(await send({...open,nav:'history'}),204);
  assert.equal(await send({...action,nav:'history'}),204);
  t.mock.timers.tick(24*60*minute);
  assert.equal(await send(open),204);
  assert.equal(await send(action),204);
  const ip={'CF-Connecting-IP':'192.0.2.109'};
  assert.equal(await send(open,ip),204);
  assert.equal(await send(action,ip),204);
  assert.equal(await send({...open,tool:'atip'}),204);
  assert.equal(await send({...open,tool:'priceatlas',actions:undefined}),204);
  assert.equal(await send({...open,tool:'businessbench',activity:true}),204);
  const mark={type:'tool-activity',tool:'businessbench',nav,used:true,
    marks:[{id:'region',first:true,choice:'bc'}]};
  assert.equal(await send(mark),204);
  assert.equal(await send({...mark,used:undefined,marks:[{id:'region',choice:'on'}]}),204);
  t.mock.timers.tick(minute);
  const report=await stats();
  assert.equal(report.actionReachBegan,first);
  assert.equal(report.totalViews,7);
  assert.deepEqual(report.interactions,[]);
  assert.deepEqual(report.actionReach,[{tool,opens:4,measured:4,estimate:2},
    {tool:'atip',opens:1,measured:0,estimate:0},{tool:'businessbench',opens:1,measured:1,estimate:1}]);
  for(const query of ['hours=48&traffic=clear','hours=48'])
    assert.deepEqual((await stats(query)).actionReach,report.actionReach);
  for(const query of ['days=7','hours=48&traffic=automation','hours=1&traffic=reloads'])
    assert.ok(!('actionReach' in await stats(query)));
  assert.ok(!('actionReach' in await stats('hours=48',{})));
  for(const query of ['hours=1','days=1'])
    assert.deepEqual((await stats(query)).actionReach.find(r=>r.tool===tool),{tool,opens:2,measured:2,estimate:2});
  const saved=sql.prepare('SELECT * FROM action_reach_minutes WHERE tool=?').all(tool);
  assert.doesNotMatch(JSON.stringify(saved),/192\.0\.2|test-only|Chrome/);
  assert.doesNotMatch(JSON.stringify(report.actionReach),/\bw\d+|bits|192\.0\.2|test-only/);
  const ordinary=sql.prepare('SELECT a FROM reach_minutes WHERE minute=? AND tool=?').get(saved[0].minute,tool);
  const word=v=>Object.entries(v).filter(([k])=>/^w\d+$/.test(k));
  assert.notDeepEqual(word(JSON.parse(saved[0].a)),word(JSON.parse(ordinary.a).opens));
  t.mock.timers.tick(48*60*minute);
  assert.deepEqual((await stats()).actionReach,[]);
  assert.equal(sql.prepare('SELECT count(*) n FROM action_reach_minutes').get().n,0);
  assert.equal((await stats('days=7')).totalViews,7);
});

test('meaningful actions are strictly gated, count by action time and stay separate from first inputs',async t=>{
  const {send,stats,sql}=setup(t);
  const tool='namewaves',nav='navigate',action={tool,nav,type:'tool-action'};
  assert.equal(await send(action,{Origin:'https://elsewhere.test'}),403);
  for(const patch of [{tool:'businessbench'},{tool:'site'},{tool:'pwncheck-kanon'},{tool:'noticeguide'},
      {tool:'unknown-tool'},{query:'value'},{value:2},{address:'test'},{automated:'yes'}])
    assert.equal(await send({...action,...patch}),400);
  for(const headers of [{DNT:'1'},{'Sec-GPC':'1'},{'CF-Connecting-IP':''},{'User-Agent':'HeadlessChrome/122'},
      {'User-Agent':'Googlebot/2.1'}])assert.equal(await send(action,headers),204);
  for(const patch of [{nav:'unknown'},{nav:'reload'},{nav:undefined},{automated:true}]){
    assert.equal(await send({...action,...patch}),204);
    assert.equal(await send({...action,...patch,type:'pageview',actions:true}),204);
  }
  assert.equal(await send({type:'pageview',tool,nav,actions:true}),204);
  assert.equal(await send({type:'engaged',tool,nav}),204);
  t.mock.timers.tick(60000);
  assert.deepEqual((await stats()).actionReach,[{tool,opens:1,measured:0,estimate:0}]);
  assert.equal(await send(action),204);
  t.mock.timers.tick(60*60000);
  const recent=await stats('hours=1&traffic=opens');
  assert.equal(recent.totalViews,0);
  assert.deepEqual(recent.actionReach,[{tool,opens:0,measured:1,estimate:1}]);
  assert.deepEqual((await stats()).interactions,[{tool,views:1}]);
  assert.equal(sql.prepare("SELECT sum(hits) AS n FROM event_limits WHERE kind='tool-action'").get().n,1);
  sql.exec('DROP TABLE action_reach_minutes; CREATE TABLE action_reach_minutes(broken TEXT)');
  const partial=await stats();
  assert.equal(partial.actionReach,null);
  assert.equal(partial.totalViews,1);
  assert.equal(partial.reach[0].estimate,1);
});

test('weekly IP estimates span seven dates per filter, expire independently and preserve daily actions',async t=>{
  const {send,stats,sql}=setup(t),tool='namewaves',day=86400000;
  const open={type:'pageview',tool,nav:'navigate',actions:true}, action={type:'tool-action',tool,nav:'navigate'};
  for(let i=0;i<7;i++){
    if(i)t.mock.timers.tick(day);
    await send(open);await send(action);
  }
  const other={'CF-Connecting-IP':'192.0.2.123'};
  await send(open,other);await send(action,other);
  await send({...open,nav:'reload'});
  await send({...open,automated:true});
  const daily=await stats('days=7&traffic=opens');
  assert.deepEqual(daily.dailyActions,[{tool,opens:8,measured:8}]);
  assert.deepEqual(daily.weeklyActionReach,[{tool,covered:8,estimate:2}]);
  assert.deepEqual(daily.weekViews,[{tool,measured:8,estimate:2}]);
  for(const [filter,n,unique] of [['',10,2],['&traffic=clear',9,2],['&traffic=reloads',1,1],['&traffic=automation',1,1]]){
    const report=await stats('days=7'+filter);
    assert.deepEqual(report.weekViews,[{tool,measured:n,estimate:unique}]);
    if(unique===1)assert.equal(report.dailyActions,undefined);
  }
  assert.doesNotMatch(JSON.stringify(daily),/d\dw\d|192\.0\.2|test-only/);
  t.mock.timers.tick(day);
  const next=await stats('days=7&traffic=opens');
  assert.deepEqual(next.weeklyActionReach,[{tool,covered:7,estimate:2}]);
  assert.deepEqual(next.weekViews,[{tool,measured:7,estimate:2}]);
  t.mock.timers.tick(7*day);
  assert.deepEqual((await stats('days=7')).weeklyActionReach,[]);
  for(const table of ['action_week_marks','view_week_days','action_reach_minutes'])
    assert.equal(sql.prepare('select count(*) n from '+table).get().n,0);
  for(const window of ['days=30','months=3','days=365']){
    const long=await stats(window);
    assert.deepEqual(long.dailyActions,daily.dailyActions);
    assert.equal(long.weeklyActionReach,undefined);
    assert.equal(long.weekViews,undefined);
  }
});

test('migrate surviving minute counts once, never infer missing weekly marks',async t=>{
  const {send,stats,sql}=setup(t),tool='namewaves',nav='navigate';
  await send({type:'pageview',tool,nav,actions:true});
  await send({type:'tool-action',tool,nav});
  sql.exec('DROP TABLE action_days; DROP TABLE action_week_marks; DROP TABLE action_upgrade');
  t.mock.timers.tick(60000);
  const before=await stats('days=7');
  assert.deepEqual(before.dailyActions,[{tool,opens:1,measured:1}]);
  assert.deepEqual(before.weeklyActionReach,[{tool,covered:0,estimate:null}]);
  await send({type:'tool-action',tool,nav});
  for(let i=0;i<2;i++){
    const after=await stats('days=7');
    assert.deepEqual(after.dailyActions,[{tool,opens:1,measured:2}]);
    assert.deepEqual(after.weeklyActionReach,[{tool,covered:1,estimate:1}]);
    assert.ok(after.weeklyBegan>after.actionReachBegan);
  }
});

test('burst comparison withstands rotating IPs and recomputes reach for returning IPs',async t=>{
  const {send,stats}=setup(t),tool='namewaves',nav='navigate',first=Date.now();
  const open={type:'pageview',tool,nav,actions:true},action={type:'tool-action',tool,nav};
  const ip=i=>({'CF-Connecting-IP':'192.0.2.'+i});
  for(let i=1;i<=9;i++){
    if(i===5)t.mock.timers.tick(60000);
    await send(open,ip(i));await send(action,ip(i));
  }
  t.mock.timers.tick(5*60000);
  await send(open,ip(1));await send(action,ip(1));
  t.mock.timers.tick(60000);
  const special=await stats();
  assert.equal(special.totalViews,10);
  assert.deepEqual(special.burstReview,[{tool,held:9,kept:1,estimate:1,actionEstimate:1}]);
  assert.equal(special.inputTimelines,undefined);
  assert.doesNotMatch(JSON.stringify(special.burstReview),/bits|skip|timeline|192\.0\./);
  assert.equal((await stats('hours=48')).burstReview,undefined);
  const week=await stats('days=7&traffic=opens');
  assert.deepEqual(week.burstReview,special.burstReview);
  assert.deepEqual(week.minuteSummary,[{tool,active:3,peak:5,five:9}]);
  assert.equal((await stats('days=30&traffic=opens')).burstReview,undefined);
  assert.equal((await stats('hours=48&traffic=reloads')).burstReview,undefined);
  assert.ok(Date.now()>first);
});

test('near-uniform burst spans networks and minutes, preserving opens, actions and closed history',async t=>{
  const {send,stats,sql,tick,history}=setup(t),tool='namewaves',nav='navigate';
  const open={type:'pageview',tool,nav,actions:true},action={type:'tool-action',tool,nav};
  const ip=i=>({'CF-Connecting-IP':'192.0.2.'+i});
  // The first minute has seven opens. The second has twelve and eleven
  // inputs. Neither minute alone qualifies. Four distinct networks in total.
  for(let i=1;i<=19;i++){
    if(i===8)t.mock.timers.tick(60000);
    const asn=64512+(i<8?0:2)+i%2;
    assert.equal(await send(open,ip(i),asn),204);
    if(i!==19)assert.equal(await send({type:'engaged',tool,nav},ip(i),asn),204);
    if(i===2)assert.equal(await send(action,ip(i),asn),204);
  }
  t.mock.timers.tick(5*60000);
  await send(open,ip(2));await send(action,ip(2));
  t.mock.timers.tick(60000);
  const expected=[{tool,held:19,kept:1,estimate:1,actionEstimate:1}];
  for(const period of ['hours=48','days=1','days=7']){
    const r=await stats(period+'&traffic=opens');
    assert.equal(r.totalViews,20);
    assert.equal(r.interactions[0].views,18);
    assert.deepEqual(r.burstReview,expected);
  }
  t.mock.timers.tick(Date.parse('2026-12-28T00:00:00Z')-Date.now());
  await tick();
  const read=async window=>(await (await history('tool='+tool+'&days=30&window='+window)).json()).rows[0];
  const closed=await read('48h');
  assert.deepEqual([closed.opens,closed.inputs,closed.actionSignals,closed.held,closed.kept],[20,18,2,19,1]);
  assert.equal((await read('7d')).held,19);
  // Simulate an older, already-finalized snapshot at the same cutoff.
  // A retry must never overwrite it using the newly deployed rule.
  sql.exec(`UPDATE ranking_history SET summary=json_set(summary,'$.tools.namewaves.held',0,
    '$.tools.namewaves.kept',20) WHERE period='48h'`);
  await tick();
  assert.equal((await read('48h')).held,0);
  t.mock.timers.tick(15*60000);
  await tick();
  const saved=sql.prepare("SELECT counts FROM review_days WHERE day='2026-12-27'").get().counts;
  assert.doesNotMatch(saved,/network|6451[2-5]|Chrome|asn/);
  t.mock.timers.tick(3*86400000);
  await send(open,ip(2));
  assert.deepEqual((await stats('days=7&traffic=opens')).burstReview,[{...expected[0],kept:2}]);
});

test('one exception needs 16 opens, 4 known networks and an identified, single browser family',async t=>{
  const {send,stats}=setup(t),tool='namewaves',nav='navigate';
  let held=0,total=0;
  for(const [n,p,networks,family,flag] of [
    [9,8,4,'same',false],[15,1,4,'same',false],[16,14,4,'same',false],
    [16,15,3,'same',false],[16,15,4,'mixed',false],[16,1,4,'other',false],
    [16,1,4,'same',true],[16,15,4,'same',true],[8,8,1,'same',true]
  ]){
    for(let i=0;i<n;i++){
      const asn=i%4<networks?64512+i%4:0;
      const headers={'CF-Connecting-IP':'192.0.2.'+(++total)};
      if(family==='mixed'&&!i)headers['User-Agent']='Mozilla/5.0 Firefox/135.0';
      if(family==='other')headers['User-Agent']='Unclassified';
      await send({type:'pageview',tool,nav},headers,asn);
      if(i<p)await send({type:'engaged',tool,nav},headers,asn);
    }
    if(flag)held+=n;
    t.mock.timers.tick(4*60000);
    const report=await stats();
    assert.equal(report.burstReview[0].held,held,[n,p,networks,family].join(' '));
    assert.equal(report.totalViews,total);
  }
  assert.equal((await stats('days=7&traffic=opens')).burstReview[0].held,held);
});

test('Today uses covered action IPs and keeps later actions outside a burst',async t=>{
  const {send,stats}=setup(t),tool='namewaves',nav='navigate';
  const open={type:'pageview',tool,nav,actions:true},action={type:'tool-action',tool,nav};
  await send(open);await send(action);
  const single=await stats('days=1&traffic=opens');
  assert.equal(single.actionReach[0].estimate,1);
  assert.equal(single.burstReview[0].actionEstimate,1);
  assert.equal(single.weeklyActionReach,undefined);
  assert.equal(single.dailyActions,undefined);
  for(let i=1;i<8;i++){
    const ip={'CF-Connecting-IP':'192.0.2.'+i};
    await send(open,ip);
    if(i<7)await send(action,ip);
  }
  t.mock.timers.tick(4*60000);
  await send(action,{'CF-Connecting-IP':'192.0.2.7'});
  const today=await stats('days=1&traffic=opens');
  assert.equal(today.actionReach[0].measured,8);
  assert.deepEqual(today.burstReview,[{tool,held:8,kept:0,estimate:0,actionEstimate:1}]);
  t.mock.timers.tick(60000);
  assert.deepEqual((await stats()).burstReview,today.burstReview);
});

test('all actions held means zero outside the burst, missing action coverage stays unknown',async t=>{
  const {send,stats}=setup(t),nav='navigate';
  for(let i=0;i<8;i++){
    await send({type:'pageview',tool:'namewaves',nav,actions:true});
    await send({type:'tool-action',tool:'namewaves',nav});
    await send({type:'pageview',tool:'importtrail',nav});
  }
  t.mock.timers.tick(60000);
  for(const period of ['hours=8','days=1','days=7']){
    const report=await stats(period+'&traffic=opens');
    const find=tool=>report.burstReview.find(r=>r.tool===tool);
    assert.equal(find('namewaves').held,8);
    assert.equal(find('namewaves').actionEstimate,0,period);
    assert.equal(find('importtrail').actionEstimate,null,period);
  }
});

test('toolbar questions are gated, independent from counts, and exposed only to the owner',async t=>{
  const {send,stats,read,sql}=setup(t);
  const event={type:'suggestion',tool:'robotwatch',target:'radarscope',nav:'navigate',kind:'show'};
  for(const invalid of [{tool:'site'},{tool:'noticeguide'},{target:'robotwatch'},{target:'foo://test'},
    {target:'missing-tool-id'},{kind:'open'},{url:'not allowed'},{automated:1}]){
    assert.equal(await send({...event,...invalid}),400);
  }
  for(const headers of [{DNT:'1'},{'Sec-GPC':'1'},{'User-Agent':'Googlebot/2.1'}])assert.equal(await send(event,headers),204);
  for(const blocked of [{automated:true},{nav:'unknown'},{nav:'reload'}])assert.equal(await send({...event,...blocked}),204);
  assert.equal(await send(event),204);
  assert.equal(await send({...event,kind:'follow'}),204);
  assert.equal((await read('?days=7',{})).status,401);
  const model=activityReport(await (await read()).json(),7);
  assert.deepEqual(model.questions,[{tool:'robotwatch',target:'radarscope',shown:1,followed:1}]);
  assert.equal(sql.prepare('SELECT COUNT(*) n FROM counts').get().n,0);
  assert.deepEqual((await stats()).actionReach,[]);
});

test('scheduled count-only history is private, distinguishes quiet dates and survives mark expiry', async t=>{
  const {send,sql,tick,history,stats}=setup(t);
  const tool='namewaves',nav='navigate',open={type:'pageview',tool,nav,actions:true};
  const q='tool='+tool+'&days=30&window=';
  assert.equal((await history(q+'48h',{})).status,401);
  for(const invalid of [q+'1d',q+'7d&tool=sky',q+'7d&days=90','tool=site&days=90&window=48h',
      'tool=pwncheck-kanon&days=90&window=48h','tool=namewaves&days=400&window=48h'])
    assert.equal((await history(invalid)).status,400);
  assert.deepEqual((await (await history(q+'48h')).json()).rows,[]);
  for(let i=0;i<9;i++)await send(open,{'CF-Connecting-IP':'192.0.2.'+(i+1)});
  t.mock.timers.tick(6*60000);
  await send(open);
  await send({type:'engaged',tool,nav});
  await send({type:'tool-action',tool,nav});
  t.mock.timers.tick(60000);
  await tick();await tick();
  const snap=async window=>{
    const res=await history(q+window);
    assert.equal(res.status,200);
    assert.equal(res.headers.get('cache-control'),'no-store');
    return (await res.json()).rows;
  };
  assert.equal((await snap('48h')).length,1);
  assert.equal((await snap('48h'))[0].partial,true);
  t.mock.timers.tick(Date.parse('2026-12-28T00:00:00Z')-Date.now());
  await tick();
  for(const window of ['48h','7d']){
    const rows=await snap(window);
    assert.equal(rows.length,1);
    assert.deepEqual(rows[0],{day:'2026-12-27',end:'2026-12-28T00:00:00.000Z',partial:true,
      toolViews:10,opens:10,inputs:1,measured:10,estimate:10,actionSignals:1,actionIps:1,actionOpens:10,
      actionCovered:1,held:9,kept:1,keptIps:1,keptActionIps:1,activeMinutes:2,...(window==='7d'?{minutePeak:9,fiveViews:9}:{}),
      outsidePeak:window==='48h'?1:0,peak:window==='48h'?9:10});
  }
  const quiet=await (await history('tool=importtrail&days=90&window=7d')).json();
  assert.equal(quiet.rows[0].opens,0);
  assert.equal(quiet.rows[0].actionIps,undefined);
  t.mock.timers.tick(15*60000);
  await tick();
  t.mock.timers.tick(3*86400000);
  await send(open);await send({type:'tool-action',tool,nav});
  const week=await stats('days=7&traffic=opens');
  assert.deepEqual(week.burstReview,[{tool,held:9,kept:2,estimate:1,actionEstimate:1}]);
  assert.deepEqual(week.minuteSummary,[{tool,active:3,peak:9,five:9}]);
  assert.equal(sql.prepare('select count(*) n from review_marks').get().n,1);
  t.mock.timers.tick(8*86400000);
  await tick();
  assert.equal(sql.prepare('select count(*) n from review_marks').get().n,0);
  assert.equal(sql.prepare("select count(*) n from review_days where day='2026-12-27'").get().n,0);
  const stored=sql.prepare('select summary from ranking_history').all();
  const fields=stored.flatMap(({summary})=>Object.values(JSON.parse(summary).tools));
  assert.doesNotMatch(JSON.stringify(fields),/192\.0\.2\.|d\dw\d|test-only|browser|asn|timeline|bits|secret/);
  assert.equal((await history(q+'48h&through=2026-02-31')).status,400);
  assert.equal((await history(q+'48h&through=2026-12-27&through=2026-12-27')).status,400);
  assert.equal((await (await history(q+'48h&through=2026-12-27')).json()).rows[0].keptIps,1);
  assert.equal((await snap('48h')).at(-1).keptIps,1);
  assert.equal((await snap('7d')).at(-1).actionIps,1);
});

test('weekly summary crosses midnight, excludes opens before the window and never clears missing evidence',async t=>{
  const {send,stats,sql,tick}=setup(t),tool='namewaves';
  const open={type:'pageview',tool,nav:'navigate',actions:true};
  t.mock.timers.tick(Date.parse('2026-12-27T23:59:00Z')-Date.now());
  for(let i=0;i<4;i++)await send(open);
  t.mock.timers.tick(60000);
  for(let i=0;i<4;i++)await send(open);
  t.mock.timers.tick(15*60000);
  await tick();
  const a=await stats('days=7&traffic=opens');
  assert.deepEqual(a.minuteSummary,[{tool,active:2,peak:4,five:8}]);
  assert.equal(a.burstReview[0].held,8);
  await tick();
  t.mock.timers.tick(86400000);
  await tick();
  const b=await stats('days=2&traffic=opens');
  assert.deepEqual(b.minuteSummary,[{tool,active:1,peak:4,five:4}]);
  assert.equal(b.burstReview[0].held,0);
  sql.exec("DELETE FROM review_days WHERE day='2026-12-27'");
  t.mock.timers.tick(2*86400000);
  const missing=await stats('days=7&traffic=opens');
  assert.deepEqual(missing.burstReview,[]);
  assert.deepEqual(missing.minuteSummary,[]);
});

test('search reconciliation keeps original UTC referrers apart from Pacific counts, including the six activity tools',async t=>{
  const {referrals,postEvent,send,sql}=setup(t);
  assert.equal((await referrals('',{})).status,401);
  assert.equal((await referrals('',{...owner,Origin:'https://other.example'})).status,403);
  for(const q of ['?days=0','?days=366','?days=2&days=3','?through=2026-02-30','?through=2026-12-27','?other=0'])
    assert.equal((await referrals(q)).status,400);
  const initial=await referrals();
  assert.equal(initial.headers.get('cache-control'),'no-store');
  assert.ok((await initial.json()).rows.every(r=>r.google===null));
  const pg={type:'pageview',nav:'navigate',tool:'pantryprices',via:'google.com',actions:true};
  for(let i=0;i<3;i++)assert.equal(await send(pg),204); // pre-upgrade client
  const old=await (await referrals()).json();
  assert.equal(old.began,null);
  const group='X-CoolCode-Referral';
  const first=await postEvent({...pg,searchSource:'google'});
  const tag=first.headers.get(group);
  assert.match(first.headers.get('access-control-expose-headers'),/X-CoolCode-Referral/);
  assert.match(tag,/^2026-12-26\|google\|[0-9a-f]{24}$/);
  assert.equal((await postEvent({...pg,via:'google.ca',searchSource:'google',tool:'tuitiontrail'},
    {'CF-Connecting-IP':'192.0.2.90'})).headers.get(group),tag);
  for(const extra of [{nav:'reload',via:'reload'},{nav:'history',via:'history'},{automated:true},{nav:'unknown'},
    {via:'google.example'},{via:'bing.com'},{via:'google.com',searchSource:'another'}]){
    assert.equal((await postEvent({...pg,searchSource:'google',...extra})).headers.get(group),null);
  }
  for(const signal of ['DNT','Sec-GPC'])
    assert.equal((await postEvent({...pg,searchSource:'google'},{[signal]:'1'})).headers.get(group),null);
  const other=await postEvent({...pg,actions:false,searchSource:'googleOther'});
  assert.equal(other.headers.get(group),null);
  const duck=await postEvent({...pg,tool:'businessbench',activity:true,via:'duckduckgo.com',searchSource:'duckduckgo'});
  await send({...pg,via:'bing.com',searchSource:'bing'});
  const count=()=>sql.prepare("select sum(total) as n from counts where type='pageview'").get().n;
  const before=count();
  await send({type:'tool-action',nav:'navigate',tool:pg.tool,referral:tag});
  await send({type:'tool-action',nav:'navigate',tool:pg.tool,referral:tag.replace('google','bing')});
  await send({type:'tool-action',nav:'history',tool:pg.tool,referral:tag});
  await send({type:'tool-activity',tool:'businessbench',nav:'navigate',used:true,
    marks:[{id:'region',first:true,choice:'bc'}],referral:duck.headers.get(group)});
  assert.equal(count(),before);
  t.mock.timers.tick(8*3600000);
  const report=await (await referrals('?days=3')).json();
  const [missing,yesterday,today]=report.rows;
  assert.equal(report.began,'2026-12-26');
  assert.equal(missing.bing,null);
  assert.equal(yesterday.partial,true);
  assert.deepEqual(yesterday.google,{total:4,opens:2,actions:1});
  assert.deepEqual(yesterday.googleOther,{total:1,opens:1,actions:0});
  assert.deepEqual(yesterday.bing,{total:1,opens:1,actions:0});
  assert.deepEqual(yesterday.duckduckgo,{total:1,opens:1,actions:1});
  assert.deepEqual(today.google,{total:0,opens:0,actions:0});
  assert.equal(today.current,true);
  assert.deepEqual(report.legacy,[{day:'2026-12-27',google:8,duckduckgo:null,bing:null}]);
  assert.deepEqual(sql.prepare('pragma table_info(search_referral_days)').all().map(x=>x.name),
    ['day','source','total','opens','actions']);
  assert.ok(!JSON.stringify(report).includes('pantryprices'));
});

test('a first action just over Pacific midnight belongs to the landing date, including summer time',async t=>{
  const {referrals,postEvent,send}=setup(t);
  t.mock.timers.setTime(Date.parse('2027-07-10T06:59:59Z'));
  const tag=(await postEvent({type:'pageview',tool:'pantryprices',actions:true,via:'bing.com',nav:'navigate',
    searchSource:'bing'})).headers.get('X-CoolCode-Referral');
  assert.match(tag,/^2027-07-09\|bing\|/);
  t.mock.timers.tick(5000);
  await send({type:'tool-action',tool:'pantryprices',nav:'navigate',referral:tag});
  const results=await (await referrals('?days=2')).json();
  assert.deepEqual(results.rows.map(r=>r.bing.actions),[1,0]);
  assert.equal(results.through,'2027-07-10');
});

test('address rules require the owner, enforce exact addresses and never disclose or persist an IP',async t=>{
  const {rules,sql}=setup(t);
  const action={action:'current',days:1};
  assert.equal((await rules(null,{},{})).status,401);
  assert.equal((await rules(action,{},{})).status,401);
  assert.equal((await rules(action,{Origin:'https://elsewhere.example'})).status,403);
  assert.equal((await rules(action,{'Content-Type':'text/plain'})).status,415);
  for(const address of ['','192.0.2.0/24','192.0.2.56:80','192.0.2.256','192.00.2.56','192.2','*','2001:db8::/64','fe80::1%2','::1::2']){
    assert.equal((await rules({action:'add',address,days:1})).status,400,address);
  }
  assert.equal((await rules({...action,days:-1})).status,400);
  assert.equal((await rules({...action,address:'192.0.2.56'})).status,400);
  assert.equal((await rules(action,{'CF-Connecting-IP':''})).status,400);
  const response=await rules();
  assert.equal(response.headers.get('cache-control'),'no-store');
  assert.deepEqual(await response.json(),{available:true,rules:[]});
  const ip='2001:0db8:0:0:0:0:0:2';
  const {rules:[rule]}=await (await rules({action:'add',address:ip,days:0})).json();
  assert.deepEqual(Object.keys(rule).sort(),['created','current','expires','family','id']);
  assert.equal(rule.family,6);
  assert.equal(rule.current,false);
  assert.equal(rule.expires,0);
  const saved=sql.prepare('SELECT * FROM owner_traffic_exclusions').get();
  assert.match(saved.digest,/^[0-9a-f]{64}$/);
  assert.doesNotMatch(JSON.stringify(saved),/2001:|db8:/);
  const conn={'CF-Connecting-IP':'2001:db8::2'};
  const renewed=await (await rules(action,conn)).json();
  assert.equal(renewed.rules.length,1);
  const [updated]=renewed.rules;
  assert.equal(updated.current,true);
  assert.notEqual(updated.id,rule.id);
  assert.equal(updated.expires-updated.created,86400000);
  const stale=await (await rules({action:'remove',id:rule.id})).json();
  assert.equal(stale.rules.length,1);
  t.mock.timers.tick(86400001);
  assert.deepEqual((await (await rules()).json()).rules,[]);
  assert.equal(sql.prepare('SELECT count(*) n FROM owner_traffic_exclusions').get().n,0);
});

test('exact IP rules mark new opens and actions without dropping reach or referrers',async t=>{
  const {rules,postEvent,sql,send}=setup(t);
  const tool='pantryprices',nav='navigate',action={type:'tool-action',tool,nav};
  const open={type:'pageview',tool,nav,actions:true,via:'google.com',searchSource:'google'};
  const group='X-CoolCode-Referral';
  const first=await postEvent(open);
  assert.ok(first.headers.get(group));
  assert.equal(await send(action),204);
  const prior=()=>['counts','traffic_open_days','action_days','action_reach_minutes','source_days']
    .map(name=>sql.prepare('SELECT * FROM '+name).all());
  const before=prior();
  assert.ok(before.every(rows=>rows.length));
  const {rules:[self]}=await (await rules({action:'current',days:7})).json();
  assert.equal(self.current,true);
  assert.equal(self.family,4);
  for(const address of ['192.0.2.56','::ffff:192.0.2.56']){
    const headers={'CF-Connecting-IP':address};
    const excluded=await postEvent(open,headers);
    assert.equal(excluded.status,204);
    assert.ok(excluded.headers.get(group));
    assert.equal(await send(action,headers),204);
    assert.equal(await send({type:'engaged',tool,nav},headers),204);
  }
  assert.notDeepEqual(prior(),before);
  const marked=()=>sql.prepare('SELECT sum(opens) o,sum(actions) a FROM owner_counter_minutes').get();
  assert.deepEqual({...marked()},{o:2,a:2});
  const other={'CF-Connecting-IP':'192.0.2.57'};
  assert.ok((await postEvent(open,other)).headers.get(group));
  assert.equal((await (await rules(null,other)).json()).rules[0].current,false);
  assert.deepEqual((await (await rules({action:'remove',id:self.id})).json()).rules,[]);
  assert.ok((await postEvent(open)).headers.get(group));
  assert.equal(sql.prepare('SELECT sum(total) n FROM traffic_open_days WHERE tool=?').get(tool).n,5);
  assert.deepEqual({...marked()},{o:2,a:2});
});

test('AI signals are disjoint UTC arrivals, retain original referrers and separate automation',async t=>{
  const {send,sql,stats}=setup(t);
  const view={type:'pageview',tool:'atip',nav:'navigate',via:'unknown'};
  const {aiBreakdown}=await import('../admin/ai-referrals.mjs');
  await send(view);
  assert.deepEqual((await stats('days=1')).aiSources.rows,[]);
  const reports=[
    {ai:'none'}, {ai:'none'}, {ai:'chatgpt:tag'},
    {via:'chatgpt.com',ai:'chatgpt:ref'}, {via:'chatgpt.com',ai:'chatgpt:both'},
    {via:'chatgpt.com',ai:'chatgpt:both',automated:true},
    {via:'claude.ai',ai:'claude:ref'}, {via:'google.com',ai:'gemini:both'},
    {ai:'conflict',via:'bing.com'}, {ai:'perplexity:tag',automated:true},
    {ai:'chatgpt:tag',nav:'reload',via:'reload'}, {ai:'chatgpt:tag',nav:'history',via:'history'},
    {ai:'chatgpt:tag',via:'internal'}, {ai:'chatgpt:tag',nav:'unknown'},
    {ai:'chatgpt:tag',via:'google.com'}, {ai:'chatgpt:both'}, {ai:'fake:tag'},
    {ai:'private?secret=example'}, {ai:'chatgpt:tag:secret'}
  ];
  for(const r of reports)assert.equal(await send({...view,...r}),204);
  const report=await stats('days=7');
  assert.equal(report.totalViews,1+reports.length);
  assert.equal(report.sources.find(r=>r.domain==='chatgpt.com').views,3);
  const p=report.aiSources;
  assert.equal(p.first,'2026-12-27');
  assert.equal(p.rows.filter(r=>r.signal==='checked').length,1);
  assert.deepEqual(aiBreakdown(p,'chatgpt').total,{ref:1,tag:1,both:1,total:3,conflict:1});
  assert.equal(aiBreakdown(p,'chatgpt','automated').total.both,1);
  assert.equal(aiBreakdown(p,'chatgpt','all').total.total,4);
  assert.equal(aiBreakdown(p).total.total,5);
  assert.equal(aiBreakdown(p,'','all').total.total,7);
  assert.equal(aiBreakdown(p,'','automated').total.total,2);
  assert.equal(aiBreakdown(p,'copilot').total.total,0);
  assert.equal(aiBreakdown({...p,rows:[...p.rows,p.rows[0]]}),null);
  assert.doesNotMatch(JSON.stringify(sql.prepare('SELECT * FROM ai_referral_days').all()),/secret|\.com|atip|192\.0/);
  assert.equal((await stats('hours=48')).aiSources,undefined);
  assert.equal((await stats('days=7&traffic=opens')).aiSources,undefined);
});
