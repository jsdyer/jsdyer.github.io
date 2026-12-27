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
  const send=async (data,headers={})=>{
    const req=new Request(host+'/event',{method:'POST',headers:{Origin:host,'User-Agent':'Mozilla/5.0 Chrome/127.0',
      'CF-Connecting-IP':'192.0.2.56',...headers},body:JSON.stringify(data)});
    const work=[];
    const response=await worker.fetch(req,env,{waitUntil(p){work.push(p)}});
    await Promise.all(work);
    return response.status;
  };
  const read=(query='?days=7',headers=owner)=>worker.fetch(new Request(host+'/admin/tool-activity'+query,{headers}),env);
  const stats=async (query='hours=48&traffic=opens',headers=owner)=>{
    const response=await worker.fetch(new Request(host+'/admin/stats?'+query,{headers}),env);
    assert.equal(response.status,headers.Authorization?200:401);
    assert.equal(response.headers.get('cache-control'),'no-store');
    return response.json();
  };
  return {send,read,sql,stats};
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
