import {upgradeTraffic} from './traffic-schema.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {missingKinds,serviceKinds} from '../admin/request-kinds.mjs';
import {missingKind} from '../assets/missing-page.mjs';
import {matchesFilter} from '../admin/traffic-filter.mjs';
import {busyMinutes,detailSlice,asnReport} from '../admin/traffic-detail.mjs';
import {countrySummary} from '../admin/country-map.mjs';

const src=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker,stats,checkD1Budget,d1Mode}=await import('data:text/javascript;base64,'+
  Buffer.from(src+'\nexport {stats,checkD1Budget,d1Mode}').toString('base64'));
const origin='https://coolcode.ca';
function setup(t) {
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-24T07:00:00Z')});
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(`CREATE TABLE counts(day TEXT,tool TEXT,experiment TEXT,variant TEXT,type TEXT,total INTEGER,
    PRIMARY KEY(day,tool,experiment,variant,type));
    CREATE TABLE reports(status TEXT);
    CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT);
    CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client));`);
  upgradeTraffic(sql);
  const db={prepare(q){return {args:[],bind(...args){this.args=args;return this},
    run(){return {results:sql.prepare(q).all(...this.args)}},
    async all(){return this.run()},
    async first(field){const row=this.run().results[0];return field ? row?.[field] : row;}
  }},async batch(rows){
    sql.exec('BEGIN');
    try{const result=rows.map(s=>s.run());sql.exec('COMMIT');return result}
    catch(e){sql.exec('ROLLBACK');throw e}
  }};
  const env={DB:db,TOOL_REACH_KEY:'test-only'};
  const send=async(data={},overrides={},cf={country:'CA',asn:852},route='/event')=>{
    const r=new Request(origin+route,{method:'POST',headers:{Origin:origin,'Content-Type':'text/plain',
      'CF-Connecting-IP':'192.0.2.57','User-Agent':'Mozilla/5.0 Chrome/121.4.1 confidential',...overrides},
      body:JSON.stringify({type:'pageview',tool:'atip',nav:'navigate',asn:1234567,country:'GB',...data})});
    r.cf=cf;
    const work=[];
    const res=await worker.fetch(r,env,{waitUntil(p){work.push(p)}});
    await Promise.all(work);
    return res.status;
  };
  const read=async (mode='opens',q='hours=12')=>{
    const request=new URL(origin+'/admin/stats?'+q+(mode==='all'?'':'&traffic='+mode));
    const m=(await stats(db,request,new Date(),env.TOOL_REACH_KEY)).body;
    assert.ok(matchesFilter(m,mode));
    return m;
  };
  return {sql,send,read,env};
}
test('the same accepted loads back every dashboard, with separate reach and no agent string', async t=>{
  const {send,read,sql}=setup(t);
  for(const data of [{},{tool:'priceatlas'},{nav:'history'},{nav:'reload'},{nav:'unknown'},
    {nav:'bad free text'},{nav:undefined},{automated:true},{tool:'site'}]) assert.equal(await send(data),204);
  assert.equal(await send({nav:'reload'},{'User-Agent':'Googlebot/2.0'}),204);
  assert.equal(await send({},{DNT:'1'}),204);
  assert.equal(await send({type:'engaged'}),204);
  assert.equal(await send({type:'engaged',nav:'reload'}),204);
  assert.equal(await send({type:'engaged',tool:'site'}),400);
  assert.equal((await read()).totalViews,0);
  t.mock.timers.tick(60000);
  for(const q of ['hours=12','days=1','days=7']){
    const all=await read('all',q),screened=await read('clear',q),m=await read('opens',q);
    assert.deepEqual([all.totalViews,screened.totalViews,m.totalViews],[10,8,4]);
    assert.deepEqual([m.screening.recorded,m.screening.measured,m.screening.flagged,m.screening.reloads],[10,7,2,1]);
    assert.deepEqual(m.interactions.map(r=>[r.tool,r.views]),[['atip',1]]);
    assert.equal(asnReport(m).measured,4);
    assert.equal(asnReport(m).rows[0].asn,852);
    assert.equal(countrySummary(m).other,4);
    assert.equal(countrySummary(screened).rows[0].views,8);
    assert.equal(countrySummary(all).rows[0].views,10);
    if(!m.hours){assert.ok(!m.diagnostics);continue}
    assert.equal(m.breadth.total,1);
    assert.equal(m.breadth.measured,3);
    const minute=Date.now()/60000-1;
    assert.deepEqual(busyMinutes(m),[{minute,views:3,tools:2,estimate:1}]);
    const d=detailSlice(m,minute,1,4);
    assert.equal(d.covered,4);
    assert.ok(d.excluded.some(r=>r.reason==='WebDriver'));
    assert.ok(d.excluded.some(r=>r.reason==='Googlebot'));
    assert.ok(d.included.every(r=>r.browser==='Chrome'&&r.asn===852));
    assert.equal(d.anomalies[0].label,'Rejected event');
    const records=['region_days','region_minutes','asn_days','detail_minutes','unusual_minutes','use_minutes']
      .map(table=>sql.prepare('SELECT * FROM '+table).all());
    for(const value of ['192.0.2.57','121.4.1','confidential','1234567','bad free text','test-only','GB'])
      assert.ok(!JSON.stringify([m,records]).includes(value),value);
  }
});
test('old clients cannot start the clock and a failed diagnostic write rolls back all three totals',async t=>{
  const {send,read,sql}=setup(t);
  await send({nav:undefined});
  const before=await read('opens','days=1');
  assert.equal(before.interactionsBegan,null);
  assert.equal(before.screening.began,null);
  assert.equal(before.totalViews,0);
  sql.exec("CREATE TRIGGER fail_insert BEFORE INSERT ON detail_minutes BEGIN SELECT RAISE(ABORT,'test'); END");
  assert.equal(await send(),503);
  sql.exec('DROP TRIGGER fail_insert');
  assert.equal(await send(),204);
  const after=await read('opens','days=1');
  assert.deepEqual([after.totalViews,after.screening.measured,after.screening.recorded],[1,1,2]);
  assert.equal((await read('clear','days=1')).totalViews,2);
});
test('country pooling is per date, selected traffic mode and exact window; short-term details expire',async t=>{
  const {send,read,sql}=setup(t);
  for(let i=0;i<4;i++)await send();
  assert.equal(sql.prepare('SELECT label FROM region_days').get().label,'');
  t.mock.timers.tick(61*60000);
  await send();
  assert.equal(sql.prepare('SELECT label FROM region_days').get().label,'CA');
  await send({type:'engaged'});
  await send({type:'missing',kind:'cms'});
  t.mock.timers.tick(60000);
  assert.equal(countrySummary(await read('opens','hours=1')).other,1);
  assert.equal(countrySummary(await read()).rows[0].views,5);
  t.mock.timers.tick(86400000);
  await send();
  assert.equal(countrySummary(await read('opens','days=7')).other,1);
  t.mock.timers.tick(49*3600000);
  const m=await read('opens','hours=48');
  assert.equal(m.diagnostics.rows.length,0);
  for(const table of ['open_reach_minutes','open_minutes','region_minutes','detail_minutes','unusual_minutes','use_minutes'])
    assert.equal(sql.prepare('SELECT count(*) AS n FROM '+table).get().n,0);
  assert.equal((await read('opens','days=7')).totalViews,6);
});
test('missing pages, invalid requests and navigation do not disclose URLs or inflate usage',async t=>{
  const {send,read,env}=setup(t);
  for(const [path,kind] of [['/bad','page'],['/.env','config'],
    ['/.htpasswd','config'],['/directory/.HTACCESS','config'],['/.htpasswd.bak','config'],
    ['/notes.htpasswd','page'],['/.htpasswdguide','hidden'],['/wp-login.php','cms'],['/admin/','admin'],['/old.css','asset']])
    assert.equal(missingKind(path),kind);
  assert.equal(await send({type:'missing',kind:'config'}),204);
  assert.equal(await send({type:'missing',kind:'cms'},{'Sec-GPC':'1'}),204);
  assert.equal(await send({type:'missing',kind:'/not-retained'}),204);
  assert.equal(await send({type:'unknown'}),400);
  assert.equal(await send({},{},{},'/not-retained?secret=private'),404);
  assert.equal(await send(),204);
  t.mock.timers.tick(60000);
  const m=await read();
  assert.equal(m.totalViews,1);
  assert.deepEqual(m.diagnostics.anomalies.map(r=>r.kind).sort(),['Rejected event','Unknown route']);
  assert.doesNotMatch(JSON.stringify(m),/not-retained|private/);
  assert.equal((await worker.fetch(new Request(origin+'/admin/stats?hours=1&traffic=opens'),env)).status,401);
});

test('an interval merges repeated addresses across minutes and tools before counting',async t=>{
  const {send,read}=setup(t);
  await send();
  t.mock.timers.tick(60000);
  await send();
  await send({tool:'priceatlas'});
  await send({tool:'priceatlas',nav:'reload'},{'CF-Connecting-IP':'192.0.2.17'});
  t.mock.timers.tick(60000);
  const opens=await read(), clear=await read('clear');
  const minute=Date.parse(opens.through)/60000-15;
  assert.deepEqual(opens.diagnostics.slotReach,[{minute,views:3,tools:2,estimate:1}]);
  assert.deepEqual(clear.diagnostics.slotReach,[{minute,views:4,tools:2,estimate:2}]);
  assert.equal(opens.diagnostics.bursts.length,2);
});

test('scheduled cases persist minute evidence, no raw headers or reach sketches, no public reads',async t=>{
  const {sql,env,send,read}=setup(t);
  const bot={'User-Agent':'Mozilla/5.0 Chrome/154.0 OAI-SearchBot/1.3 (+https://example.test/private) shadow'};
  for(let i=0;i<6;i++)assert.equal(await send({},bot),204);
  assert.equal(await send({tool:'tuitiontrail'}),204);
  t.mock.timers.tick(60000);
  for(let i=0;i<4;i++)assert.equal(await send({nav:'reload'},bot),204);
  await send();
  await send({automated:true});
  await send({type:'engaged',tool:'tuitiontrail'});
  await send({type:'engaged'});
  const get=async(query='',auth=true)=>worker.fetch(new Request(origin+'/admin/incidents'+query,{
    headers:auth?{Authorization:'Bearer fake-credential',Origin:origin}:{}}),env);
  assert.equal((await get('',false)).status,401);
  t.mock.method(globalThis,'fetch',async()=>Response.json({id:911357}));
  t.mock.timers.tick(60000);
  await worker.scheduled({},env);
  assert.deepEqual((await (await get()).json()).items,[]);
  t.mock.timers.tick(180000);
  await worker.scheduled({},env);
  await worker.scheduled({},env);
  const list=await (await get()).json();
  assert.equal(list.items.length,1);
  const item=list.items[0];
  assert.equal(item.views,12);
  assert.equal(item.screened,12);
  assert.equal(item.flagged,11);
  assert.equal(item.estimate,1);
  assert.equal(item.peak,12);
  const response=await get('?id='+item.id);
  assert.equal(response.headers.get('cache-control'),'no-store');
  const detail=await response.json();
  assert.equal(detail.minutes.length,2);
  assert.deepEqual(detail.minutes[0].agents,[{label:'OAI-SearchBot/1',views:6}]);
  assert.equal(detail.minutes[0].allTools,7);
  assert.deepEqual(detail.minutes.map(r=>r.interactions),[0,1]);
  assert.deepEqual(detail.minutes[0].networks,[{label:'AS852',views:6}]);
  assert.equal(detail.minutes[1].signals.declared,4);
  assert.equal(detail.minutes[1].signals.automated,1);
  assert.equal(detail.minutes[1].reasons.find(x=>x.label==='WebDriver').views,1);
  assert.equal((await get('?id=bad%3Bquery')).status,400);
  assert.doesNotMatch(JSON.stringify([detail,sql.prepare('SELECT * FROM traffic_incidents').all()]),
    /shadow|private|192\.0|confidential|Mozilla|OAI-SearchBot\/1\.3|"bits"|\b[wb][0-9]+\b/);
  for (const q of ['hours=1','days=1']) {
    const all=await read('all',q),filtered=await read('opens',q);
    assert.deepEqual(all.agents,[{label:'OAI-SearchBot/1',views:10},{label:'Chrome/121',views:3}]);
    assert.deepEqual(filtered.agents,[{label:'Chrome/121',views:2}]);
    assert.ok(Date.parse(filtered.agentsBegan));
  }
  t.mock.timers.tick(49*3600000);
  assert.deepEqual((await read('all','hours=48')).agents,[]);
  assert.equal((await read('all','days=7')).agents.length,2);
  await worker.scheduled({},env);
  assert.equal((await (await get()).json()).gaps,1);
  assert.deepEqual(await (await get('?id='+item.id)).json(),detail);
});

test('cross-hour and sitewide bursts survive retries, no invented UA or missing-minute identities',async t=>{
  const {env,send,sql}=setup(t);
  await send();
  t.mock.timers.tick(60*60000);
  const m=Date.now()/60000;
  for (const tool of ['atip','tuitiontrail','priceatlas','businessbench','planetpapers']){
    sql.prepare("INSERT INTO count_minutes(minute,tool,experiment,variant,type,total) VALUES(?,?,'','','pageview',4)").run(m-2,tool);
  }
  sql.prepare("INSERT INTO count_minutes(minute,tool,experiment,variant,type,total) VALUES(?,'atip','','','pageview',6)").run(m+1);
  sql.prepare("INSERT INTO unusual_minutes VALUES(?,'Rate limited',10)").run(m);
  t.mock.timers.tick(6*60000);
  await worker.scheduled({},env);
  const all=()=>sql.prepare('SELECT * FROM traffic_incidents ORDER BY id').all();
  const before=all();
  const rows=before.map(r=>JSON.parse(r.summary));
  assert.equal(rows.filter(r=>r.tool==='atip').reduce((n,r)=>n+r.views,0),10);
  assert.equal(rows.filter(r=>r.tool==='*').reduce((n,r)=>n+r.views,0),26);
  assert.ok(rows.some(r=>r.tool==='!'&&r.unusual===10));
  assert.equal(JSON.parse(before.find(r=>JSON.parse(r.summary).tool==='!').minutes)[0].interactions,null);
  assert.ok(rows.every(r=>!r.screened&&r.estimate===null));
  assert.ok(before.every(r=>JSON.parse(r.minutes).every(m=>!m.agents.length)));
  t.mock.timers.tick(15*60000);
  await worker.scheduled({},env);
  assert.deepEqual(all(),before);
});

test('crawler checks stay separate from counting and persist as anonymous incident and daily totals',async t=>{
  const {sql,send,read,env}=setup(t);
  const minute=Date.now()/60000;
  const ua={'User-Agent':'OAI-SearchBot/1.2 https://example.test/hidden'};
  const tick=async()=>worker.scheduled({cron:'*/15 * * * *'},env);
  let broken=false;
  await send({},ua); // cold cache
  const calls=[];
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    calls.push(url);
    assert.equal(options.redirect,'manual');
    if(broken && url.endsWith('/searchbot.json'))return Response.redirect('https://example.test/untrusted');
    assert.ok(!JSON.stringify(options).includes('192.0.2.57'));
    return Response.json({creationTime:'2026-01-01T00:00:00Z',
      prefixes:broken?[]:[{ipv4Prefix:url.endsWith('/searchbot.json')?'192.0.2.0/24':'198.51.100.0/24'}]});
  });
  await tick();
  const feeds=17;
  assert.equal(new Set(calls).size,feeds);
  assert.ok(calls.includes('https://duckduckgo.com/duckassistbot.json'));
  assert.equal(sql.prepare('SELECT count(*) AS n FROM crawler_lists').get().n,feeds);
  for(let i=0;i<10;i++)assert.equal(await send({},ua),204);
  await send({},{'User-Agent':'GPTBot/2.0'});
  await send({},{'User-Agent':'Bytespider'});
  await send();
  assert.equal(calls.length,feeds);
  t.mock.timers.tick(4*60000);
  await tick();
  const all=await read('all');
  assert.equal(all.totalViews,14);
  assert.equal((await read('clear')).totalViews,1);
  assert.equal((await read('opens')).totalViews,1);
  assert.deepEqual(all.crawlerChecks.map(r=>[r.family,r.status,r.views]),[
    ['Bytespider','unsupported',1],['GPTBot','outside',1],['OAI-SearchBot','match',10],['OAI-SearchBot','unavailable',1]
  ]);
  assert.deepEqual((await read('opens','days=1')).crawlerChecks,all.crawlerChecks);
  assert.equal(Date.parse(all.crawlerChecksBegan),minute*60000);
  const stored=sql.prepare('SELECT * FROM traffic_incidents').get();
  assert.deepEqual(JSON.parse(stored.minutes)[0].checks[0],{label:'OAI-SearchBot · match',views:10});
  const totals=['crawler_days','crawler_minutes'].map(table=>sql.prepare('SELECT * FROM '+table).all());
  assert.doesNotMatch(JSON.stringify([stored,totals,all]),/192\.0\.2\.57|192\.0\.2\.0|hidden|OAI-SearchBot\/1\.2/);
  broken=true;
  t.mock.timers.tick(7*3600000);
  await tick();
  assert.equal(sql.prepare('SELECT min(fetched) AS original FROM crawler_lists').get().original,minute);
  assert.equal(sql.prepare("SELECT outcome FROM crawler_refresh WHERE source='search'").get().outcome,'HTTP 302');
  assert.equal(sql.prepare("SELECT outcome FROM crawler_refresh WHERE source='gpt'").get().outcome,'invalid list');
  assert.equal(calls.length,2*feeds+1); // Common Crawl also tried its public reference.
  broken=false;
  await tick();
  assert.equal(calls.length,3*feeds+1);
  assert.equal(sql.prepare("SELECT count(*) n FROM crawler_refresh WHERE outcome='ok'").get().n,feeds);
  await tick();
  assert.equal(calls.length,3*feeds+1);
  t.mock.timers.tick(42*3600000);
  assert.equal((await read('all','hours=48')).crawlerChecks.length,0);
  assert.deepEqual((await read('all','days=7')).crawlerChecks,all.crawlerChecks);
  assert.equal(sql.prepare('SELECT minutes FROM traffic_incidents').get().minutes,stored.minutes);
});

test('drawer retains daily per-tool evidence across low-volume days, including pre-check signals',async t=>{
  const {sql,send,read,env}=setup(t);
  const current=Date.now()/60000;
  await send({},{'User-Agent':'OAI-SearchBot/1.2'});
  await send({nav:'reload'});
  await send({nav:'history'});
  await send({type:'engaged'});
  await send({nav:'unknown'});
  await send({},{'User-Agent':'NewExampleSpider/3.9'});
  await send({tool:'site'},{'User-Agent':'Googlebot'});
  // Recreate a database from before daily tool breakdowns existed.
  sql.exec(`DELETE FROM crawler_tool_days; DELETE FROM crawler_tool_start;
    UPDATE detail_start SET first_minute=${current-2};
    INSERT INTO detail_minutes VALUES(${current-2},'planetpapers',0,'Other','Bingbot','navigate',2);
    INSERT INTO count_minutes(minute,tool,experiment,variant,type,total) VALUES(${current-2},'planetpapers','','','pageview',2);
    INSERT INTO screened_minutes VALUES(${current-2},'planetpapers','',2,0);
    INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES('2026-12-24','planetpapers','','','pageview',2);
    INSERT INTO screened_days VALUES('2026-12-24','planetpapers','',2,0);`);
  t.mock.method(globalThis,'fetch',async()=>Response.json({creationTime:'2026-12-23T11:00:00Z',prefixes:[{ipv4Prefix:'192.0.2.0/24'}]}));
  const tick=async()=>worker.scheduled({cron:'*/15 * * * *'},env);
  t.mock.timers.tick(60000);
  await tick(); await tick();
  const selected=await read('all','days=7');
  assert.equal(Date.parse(selected.crawlerToolsBegan), (current-2)*60000);
  assert.equal(selected.crawlerSources.filter(t=>t.ready).length,17);
  assert.ok(selected.crawlerSources.some(t=>t.name==='DuckAssistBot'&&t.ready));
  assert.deepEqual({...selected.toolEvidence.find(t=>t.tool==='atip')},{tool:'atip',recorded:5,screened:5,flagged:2,known:4,opens:1,reloads:1,interactions:1,activeDays:1,busiestDay:1});
  assert.deepEqual({...selected.crawlerTools.find(t=>t.tool==='planetpapers')},{tool:'planetpapers',family:'Bingbot',status:'unchecked',views:2,days:1});
  assert.equal(selected.crawlerTools.length,3);
  for(const mode of ['opens','clear','all']) {
    const q=await read(mode,'hours=12');
    assert.deepEqual(q.toolEvidence,selected.toolEvidence);
    assert.deepEqual(q.crawlerTools,selected.crawlerTools);
  }
  t.mock.timers.tick(24*3600000);
  await send({},{'User-Agent':'OAI-SearchBot/1.2'});
  await send();
  await tick();
  t.mock.timers.tick(49*3600000);
  assert.equal((await read('opens','hours=48')).crawlerTools.length,0);
  const now=await read('opens','days=7');
  assert.deepEqual({...now.crawlerTools.find(r=>r.family==='OAI-SearchBot')},
    {tool:'atip',family:'OAI-SearchBot',status:'unavailable',views:2,days:2});
  const t1=now.toolEvidence.find(r=>r.tool==='atip');
  assert.deepEqual([t1.activeDays,t1.busiestDay,t1.opens],[2,1,2]);
  await send();await send();await send({nav:'reload'});
  const t2=(await read('all','days=7')).toolEvidence.find(r=>r.tool==='atip');
  assert.deepEqual([t2.activeDays,t2.busiestDay,t2.opens],[3,2,4]);
  assert.doesNotMatch(JSON.stringify(now),/NewExampleSpider|192\.0\.2\./);
});

test('legacy missing reports never touch D1, queue writes or use the pageview allowance',async t=>{
  const {send,read,env,sql}=setup(t);
  const prepare=t.mock.method(env.DB,'prepare');
  const batch=t.mock.method(env.DB,'batch');
  const kinds=[...missingKinds.keys(),'/private-url?token=secret',undefined];
  for(let i=0;i<300;i++)assert.equal(await send({type:'missing',kind:kinds[i%kinds.length]}),204);
  assert.equal(await send({type:'missing',kind:'hidden'},{DNT:'1'}),204);
  assert.equal(prepare.mock.callCount(),0);
  assert.equal(batch.mock.callCount(),0);
  assert.equal(sql.prepare('SELECT total_changes() AS n').get().n,0);
  assert.equal(await send(),204);
  assert.equal(await send({type:'engaged'}),204);
  t.mock.timers.tick(60000);
  const m=await read();
  assert.equal(m.totalViews,1);
  assert.equal(m.interactions[0].views,1);
  assert.deepEqual(m.diagnostics.anomalies,[]);
});

test('historical browser 404 categories survive minute expiry separately from views and API errors',async t=>{
  const {send,read,sql}=setup(t);
  await send();
  assert.equal(await send({type:'unknown'}),400);
  // Seed historical rows. New browser submissions must never add to them.
  for(const [kind,label] of missingKinds){
    sql.prepare('INSERT INTO unusual_minutes VALUES(?,?,1)').run(Date.now()/60000,label);
    sql.prepare('INSERT INTO unusual_days VALUES(?,?,1)').run('2026-12-24',label);
    assert.equal(await send({type:'missing',kind}),204);
  }
  assert.equal(await send({type:'missing',kind:'/private-url?token=secret'}),204);
  t.mock.timers.tick(60000);
  const recent=await read('all','hours=12');
  const kinds=[...missingKinds.values(),'Rejected event'].sort();
  assert.equal(recent.totalViews,1);
  assert.ok(serviceKinds.has('Rejected event'));
  assert.deepEqual(recent.diagnostics.anomalies.map(r=>r.kind).sort(),kinds);
  for (const mode of ['all','opens','clear']) {
    const report=await read(mode,'days=7');
    assert.equal(report.requestsBegan,'2026-12-24T07:00:00.000Z');
    assert.equal(report.totalViews,1);
    assert.deepEqual(report.requestDays.map(r=>r.kind).sort(),kinds);
    assert.ok(report.requestDays.every(r=>r.day==='2026-12-24' && r.views===1));
  }
  t.mock.timers.tick(49*3600000);
  assert.equal((await read('all','hours=48')).diagnostics.anomalies.length,0);
  assert.equal((await read('all','days=1')).requestDays.length,0);
  assert.deepEqual((await read('all','days=7')).requestDays.map(r=>r.kind).sort(),kinds);
  const saved=sql.prepare('SELECT * FROM unusual_days').all();
  assert.doesNotMatch(JSON.stringify(saved),/private-url|token|secret|192\.0\.2|confidential/);
});

test('first daily request report imports available legacy minutes once, including overlapping live counts',async t=>{
  const {send,read,sql,env}=setup(t);
  t.mock.method(globalThis,'fetch',async()=>new Response('',{status:503}));
  await send();
  const old=Math.floor(Date.now()/60000);
  sql.prepare("INSERT INTO unusual_minutes VALUES(?,'404 · missing page',1)").run(old);
  sql.prepare("INSERT INTO unusual_minutes VALUES(?,'404 · missing page',1)").run(old+1);
  sql.prepare("INSERT INTO unusual_minutes VALUES(?,'404 · missing asset',7)").run(old-600);
  sql.prepare("INSERT INTO unusual_minutes VALUES(?,'404 · CMS path',8)").run(old-3000);
  t.mock.timers.tick(60000);
  // A live API error creates the daily table before the one-time import.
  await send({type:'unknown'});
  await worker.scheduled({cron:'*/15 * * * *'},env);
  for(let i=0;i<2;i++){
    const report=await read('all','days=7');
    assert.equal(report.requestsBegan,'2026-12-23T21:00:00.000Z');
    assert.deepEqual(report.requestDays.map(r=>[r.day,r.kind,r.views]),[
      ['2026-12-24','404 · missing page',2],['2026-12-24','Rejected event',1],['2026-12-23','404 · missing asset',7]]);
  }
  await send({type:'missing',kind:'page'});
  assert.equal((await read('all','days=1')).requestDays[0].views,2);
});
test('a burst reuses committed maintenance without losing any counter increments',async t=>{
  const {send,sql,env}=setup(t);
  t.mock.timers.tick(4*86400000);
  const query=t.mock.method(env.DB,'prepare');
  const expiry=()=>query.mock.calls.map(c=>c.arguments[0]).filter(q=>/^DELETE FROM \w+_minutes /.test(q));
  const open={tool:'namewaves',actions:true};
  assert.equal(await send(open),204);
  const first=expiry();
  for(const table of ['count','detail','agent','reach','action_reach','automation'])
    assert.ok(first.some(q=>q.startsWith('DELETE FROM '+table+'_minutes ')),table);
  query.mock.resetCalls();
  for(let i=0;i<3;i++)assert.equal(await send(open),204);
  assert.equal(await send({tool:'namewaves',type:'engaged'}),204);
  assert.equal(await send({tool:'namewaves',type:'tool-action',asn:undefined,country:undefined}),204);
  assert.deepEqual(expiry(),[]);
  for(const [table,field] of [['counts','opened'],['count_minutes','opened'],['detail_minutes','views'],
    ['agent_minutes','opens'],['reach_minutes','measured'],['action_reach_minutes','opens'],
    ['automation_minutes','measured'],['action_days','opens']])
    assert.equal(sql.prepare('SELECT sum('+field+') n FROM '+table).get().n,4,table);
  for(const table of ['action_reach_minutes','action_days'])
    assert.equal(sql.prepare('SELECT sum(measured) n FROM '+table).get().n,1);
  t.mock.timers.tick(60000);
  assert.equal(await send(open),204);
  assert.deepEqual(expiry().sort(),first.sort());
});
test('a failed counter transaction cannot suppress expiry on the next attempt',async t=>{
  const {send,sql}=setup(t);
  t.mock.timers.tick(4*86400000);
  assert.equal(await send(),204);
  t.mock.timers.tick((48*60+1)*60000);
  sql.exec("CREATE TRIGGER fail BEFORE INSERT ON detail_minutes BEGIN SELECT RAISE(ABORT,'test'); END");
  assert.equal(await send(),503);
  sql.exec('DROP TRIGGER fail');
  assert.equal(await send(),204);
  for(const table of ['count_minutes','detail_minutes','agent_minutes']){
    const rows=sql.prepare('SELECT minute FROM '+table).all();
    assert.deepEqual(rows.map(row=>row.minute),[Date.now()/60000],table);
  }
  assert.equal(sql.prepare('SELECT sum(total) n FROM counts').get().n,2);
});
test('first-minute markers only write when coverage actually moves earlier',async t=>{
  const {send,sql}=setup(t);
  assert.equal(await send(),204);
  const began=Date.now()/60000;
  sql.exec(`CREATE TEMP TABLE changes_seen(name TEXT);
    UPDATE open_start SET first_minute=first_minute+1;
    CREATE TEMP TRIGGER track_open AFTER UPDATE ON open_start BEGIN INSERT INTO changes_seen VALUES ('open'); END;
    CREATE TEMP TRIGGER track_detail AFTER UPDATE ON detail_start BEGIN INSERT INTO changes_seen VALUES ('detail'); END`);
  assert.equal(await send(),204);
  t.mock.timers.tick(60000);
  assert.equal(await send(),204);
  for(const table of ['open_start','detail_start'])
    assert.equal(sql.prepare('SELECT first_minute FROM '+table).get().first_minute,began);
  assert.deepEqual(sql.prepare('SELECT name FROM changes_seen').all().map(r=>r.name),['open']);
});
test('old and compact daily crawler totals agree with minutes across midnight, including site loads',async t=>{
  const {send,sql,read}=setup(t);
  t.mock.timers.tick(41*3600000-60000);
  for(let day=0;day<2;day++){
    for(const tool of ['atip','site'])assert.equal(await send({tool},{'User-Agent':'OAI-SearchBot/1.0'}),204);
    t.mock.timers.tick(60000);
  }
  for(const [period,n] of [['days=7',2],['hours=1',2],['days=1',1]]){
    const m=await read('all',period);
    assert.equal(m.totalViews,2*n);
    assert.deepEqual(m.crawlerChecks.map(r=>[r.family,r.status,r.views]),[['OAI-SearchBot','unavailable',2*n]]);
    assert.deepEqual(m.crawlerTools.map(r=>[r.tool,r.family,r.status,r.views,r.days]),[['atip','OAI-SearchBot','unavailable',n,n]]);
  }
  for(const [table,n] of [['crawler_days',2],['crawler_tool_days',1],['crawler_rollups',2]])
    assert.equal(sql.prepare('SELECT sum(views) AS n FROM '+table).get().n,n);
});
test('compact limiter preserves separate event and interaction quotas, window boundaries and expiry',async t=>{
  const {send,sql}=setup(t);
  t.mock.timers.tick(41*3600000);
  assert.equal(await send(),204);
  sql.exec("UPDATE event_limits SET hits=239 WHERE kind='event'");
  assert.equal(await send(),204);
  assert.equal(await send(),429);
  assert.equal(await send({type:'engaged'}),204);
  assert.deepEqual(sql.prepare('SELECT kind,hits FROM event_limits ORDER BY kind').all().map(r=>[r.kind,r.hits]),
    [['event',240],['interaction',1]]);
  t.mock.timers.tick(300000);
  assert.equal(await send(),204);
  assert.equal(sql.prepare('SELECT count(*) AS n FROM event_limits').get().n,3);
  t.mock.timers.tick(86400000);
  assert.equal(await send(),204);
  assert.equal(sql.prepare('SELECT count(*) AS n FROM event_limits').get().n,1);
  sql.exec('DROP TABLE event_limits');
  assert.equal(await send(),204);
  assert.equal(sql.prepare('SELECT hits FROM event_limits').get().hits,1);
});

test('all five filters keep time, ranking, map and coverage across compact and historical pageviews',async t=>{
  const {send,read,sql}=setup(t);
  t.mock.timers.tick(41*3600000-60000);
  for(let i=0;i<2;i++){
    for(const nav of ['navigate','history','unknown','reload'])assert.equal(await send({nav}),204);
    for(const nav of ['navigate','unknown','reload'])
      assert.equal(await send({nav,tool:'priceatlas'},{'User-Agent':'OAI-SearchBot/1.0'}),204);
    assert.equal(await send({type:'engaged'}),204);
    t.mock.timers.tick(60000);
  }
  for(const [q,multiplier] of [['hours=1',2],['days=7',2],['days=1',1]]){
    for(const [mode,perDay] of Object.entries({all:7,clear:4,opens:2,automation:3,reloads:1})){
      const m=await read(mode,q);
      assert.deepEqual(m.availableFilters,['clear','opens','automation','reloads']);
      assert.equal(m.totalViews,perDay*multiplier,mode+' '+q);
      assert.equal((m.daily??m.intervals).reduce((n,r)=>n+r.views,0),m.totalViews);
      assert.equal(m.tools.reduce((n,r)=>n+r.views,0),m.totalViews);
      assert.equal(m.asns.reduce((n,r)=>n+r.views,0),m.totalViews);
      assert.equal(m.agents.reduce((n,r)=>n+r.views,0),m.totalViews);
      assert.equal(m.mapCountries.reduce((n,r)=>n+r.views,0),m.totalViews);
      assert.equal(m.interactions[0].views,multiplier);
      if(mode==='automation'||mode==='reloads'){
        assert.equal(m.tools.length,1);
        assert.equal(m.tools[0].tool,mode==='automation'?'priceatlas':'atip');
        if(q==='hours=1')assert.equal(m.reach[0].measured,perDay);
      }
    }
  }
  // Legacy rows remain unchanged and the compatibility views add the
  // independent compact increments exactly once.
  for(const [table,n] of [['counts',14],['screened_days',4],['traffic_screened_days',8],
    ['traffic_open_days',4],['traffic_open_minutes',4],['open_minutes',2]])
    assert.equal(sql.prepare('SELECT sum(total) AS n FROM '+table).get().n,n,table);
  sql.exec('UPDATE agent_minutes SET reloads=0; UPDATE region_minutes SET reloads=0');
  const earlier=await read('reloads','hours=1');
  assert.equal(earlier.totalViews,2);
  assert.equal(earlier.agents,null);
  assert.equal(earlier.mapCountries,null);
  assert.equal(earlier.asns[0].views,2);
});

test('five-way comparison counts one common window across days and remains stable under filters',async t=>{
  const {send,read,sql}=setup(t);
  const first=Date.parse('2026-12-26T00:00:00Z');
  t.mock.timers.tick(first-Date.now());
  sql.exec('CREATE TABLE edge_days(day TEXT PRIMARY KEY,until_ms INTEGER,limited INTEGER,summary TEXT)');
  const edge=(ms,n,cuts)=>sql.prepare('INSERT INTO edge_days VALUES(?,?,0,?)').run(
    new Date(ms-1).toISOString().slice(0,10),ms,JSON.stringify({until:ms,requests:n,cuts,sampled:true}));
  await send();
  await send({nav:'reload'});
  await send({nav:undefined});
  await send({automated:true});
  await send({type:'engaged'});
  edge(first+86400000,1000,[[1440,1000]]);
  t.mock.timers.tick(86400000);
  await send({nav:'history'});
  edge(first+86400000+2*60000,40,[[2,40]]);
  t.mock.timers.tick(2*60000);
  await send();
  t.mock.timers.tick(8*60000);
  for(const mode of ['all','clear','opens','automation','reloads']){
    const m=await read(mode,'days=2');
    assert.deepEqual(m.comparison,{from:'2026-12-26T00:00:00.000Z',through:'2026-12-27T00:02:00.000Z',
      trimStart:false,trimEnd:true,requests:1040,sampled:true,limited:false,recorded:5,screened:5,
      clear:4,automation:1,opens:2,reloads:1,interactions:1});
  }
  const today=await read('opens','days=1');
  assert.equal(today.comparison.opens,1);
  assert.equal(today.totalViews,2);
  sql.exec('UPDATE edge_days SET summary=NULL');
  const unavailable=await read('all','days=2');
  assert.equal(unavailable.comparison.requests,null);
  assert.equal(unavailable.comparison.recorded,6);
});

test('failed network writes leave exactly one view and an anonymous daily failure count',async t=>{
  const {sql,send}=setup(t);
  assert.equal(await send(),204);
  sql.exec("CREATE TRIGGER block_origin BEFORE INSERT ON network_days BEGIN SELECT RAISE(ABORT,'private diagnostic'); END");
  assert.equal(await send(),204);
  assert.equal(await send(),204);
  const saved=sql.prepare('SELECT * FROM recording_health').all().map(r=>({...r}));
  assert.deepEqual(saved,[{day:'2026-12-24',stage:'Network and country',failures:2,last_at:'2026-12-24T07:00:00.000Z'}]);
  assert.equal(sql.prepare("SELECT sum(total) n FROM counts WHERE type='pageview'").get().n,3);
  assert.equal(sql.prepare('SELECT sum(views) n FROM network_days').get().n,1);
});

test('ranking failures surface in the schedule, other jobs keep working and successful runs resume',async t=>{
  const {sql,send,env}=setup(t);
  const tick=()=>worker.scheduled({cron:'*/15 * * * *'},env);
  t.mock.method(globalThis,'fetch',async()=>Response.json({prefixes:[{ipv4Prefix:'192.0.2.0/24'}]}));
  await send();
  sql.exec('CREATE TABLE ranking_history(invalid INT)');
  await assert.rejects(tick(),/Statistics maintenance incomplete/);
  assert.equal(sql.prepare('SELECT count(*) n FROM traffic_archive_state').get().n,1);
  assert.deepEqual(sql.prepare('SELECT stage,failures FROM recording_health').all().map(r=>({...r})),
    [{stage:'Ranking archive',failures:1}]);
  sql.exec('DROP TABLE ranking_history');
  t.mock.timers.tick(15*60000);
  await tick();
  assert.equal(sql.prepare("SELECT last_at FROM recording_health WHERE stage='Archive heartbeat'").get().last_at,'2026-12-24T07:15:00.000Z');
  assert.equal(sql.prepare("SELECT sum(failures) n FROM recording_health").get().n,1);
});

function budgetSetup(t,stamp='2026-12-30T12:00:00.000Z') {
  const fixture=setup(t),{sql,env}=fixture;
  t.mock.timers.setTime(Date.parse(stamp));
  let reading={rowsRead:500,rowsWritten:200}, checks=0;
  const sample=()=>({...reading,start:new Date().toISOString().slice(0,10)+'T00:00:00.000Z',end:new Date().toISOString()});
  env.ADMIN_METRICS={d1Usage:async()=>{checks++;return sample()}};
  const check=async overrides=>{
    Object.assign(reading,overrides);
    await checkD1Budget(env,new Date());
  };
  const request=async(path,auth=true)=>{
    const headers=auth?{Authorization:'Bearer dashboard-test'}:{};
    return worker.fetch(new Request(origin+'/admin/'+path,{headers}),env);
  };
  t.mock.method(globalThis,'fetch',async()=>Response.json({id:911357}));
  const today=()=>sql.prepare('SELECT * FROM d1_budget_days WHERE day=?').get(new Date().toISOString().slice(0,10));
  return {...fixture,sample,check,request,today,checks:()=>checks};
}

test('D1 high water, time remaining, closed owner endpoints, stale data and UTC rollover',async t=>{
  const {request,sql,env,today,check,sample}=budgetSetup(t,'2026-12-30T23:00:00Z');
  assert.equal((await request('d1-budget',false)).status,401);
  assert.equal((await request('verify-owner',false)).status,401);
  const before=sql.prepare('select total_changes() n').get().n;
  assert.deepEqual(await (await request('verify-owner')).json(),{verified:true});
  assert.equal(sql.prepare('select total_changes() n').get().n,before);
  assert.equal(d1Mode({...sample(),rowsRead:4499999,rowsWritten:89999},new Date()),'normal');
  assert.equal(d1Mode({...sample(),rowsRead:4500000},new Date()),'low');
  assert.equal(d1Mode({...sample(),rowsWritten:90000},new Date()),'low');
  t.mock.timers.tick(1000);
  assert.equal(d1Mode({...sample(),rowsRead:4500000},new Date()),'normal');
  assert.equal(d1Mode({...sample(),rowsWritten:97000},new Date()),'reserve');
  assert.throws(()=>d1Mode({...sample(),rowsRead:null},new Date()));
  assert.throws(()=>d1Mode({...sample(),end:'2026-12-30T19:00:00Z'},new Date()));
  await check({rowsRead:4500000});
  assert.equal(today().mode,'normal');
  await check({rowsRead:4850000});
  await check({rowsRead:4000000});
  assert.equal(today().mode,'reserve');
  assert.equal(today().rowsRead,4850000);
  env.ADMIN_METRICS.d1Usage=async()=>{throw Error('unavailable')};
  await assert.rejects(check());
  assert.equal(today().mode,'reserve');
  const live=await (await request('stats?days=7&live=1')).json();
  assert.equal(live.paused,true);
  assert.equal(live.budget.mode,'reserve');
  t.mock.timers.tick(3600000);
  assert.equal(today(),undefined);
  const result=await (await request('d1-budget')).json();
  assert.equal(result.today,'2026-12-31');
  assert.equal(result.days.length,1);
  assert.equal(result.days[0].mode,'reserve');
  assert.equal('lastProbe' in result.days[0],false);
});

test('non-open burst keeps raw, crawler and open counts with one extra check across tools',async t=>{
  const {sql,send,check,checks,today}=budgetSetup(t);
  await check();
  const crawler={'User-Agent':'Mozilla/5.0 (compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot)'};
  for(let i=0;i<16;i++)assert.equal(await send({},crawler),204);
  assert.equal(checks(),2);
  assert.ok(today().burstAt);
  assert.equal(today().mode,'normal');
  assert.equal(sql.prepare("SELECT sum(views) n FROM crawler_minutes").get().n,16);
  assert.equal(sql.prepare("SELECT sum(raw) n FROM agent_minutes").get().n,12);
  assert.equal(sql.prepare("SELECT sum(views) n FROM detail_minutes").get().n,16);
  for(let i=0;i<14;i++)assert.equal(await send({tool:'businessbench',nav:'reload'}),204);
  assert.equal(checks(),2);
  assert.equal(await send({actions:true}),204);
  const counter=sql.prepare("SELECT total,opened FROM counts WHERE tool='atip'").get();
  assert.equal(counter.total,17);
  assert.equal(counter.opened,1);
  assert.equal(sql.prepare("SELECT sum(raw) n FROM agent_minutes").get().n,25);
  t.mock.timers.tick(60000);
  assert.equal(await send({},crawler),204);
  assert.equal(sql.prepare("SELECT sum(raw) n FROM agent_minutes").get().n,26);
});

test('low and reserve preserve meaningful actions, filtered rankings and sources, avoid non-open writes in reserve',async t=>{
  const {sql,send,check,checks,request,today}=budgetSetup(t);
  await check({rowsWritten:77000});
  assert.equal(await send({nav:'reload'}),204);
  assert.equal(checks(),1);
  t.mock.timers.tick(121000);
  assert.equal(await send({nav:'reload'}),204);
  assert.equal(checks(),2);
  await check({rowsWritten:90100});
  assert.equal(today().mode,'low');
  const day=today().day;
  assert.equal(await send({nav:'reload'}),204);
  assert.equal(await send({via:'bing.com',searchSource:'bing',actions:true}),204);
  assert.equal(await send({type:'tool-action',tool:'atip',nav:'navigate',asn:undefined,country:undefined}),204);
  assert.equal(sql.prepare('SELECT sum(opens) n FROM search_referral_days').get().n,1);
  assert.equal(sql.prepare('SELECT sum(measured) n FROM action_reach_minutes').get().n,1);
  await check({rowsWritten:97000});
  const changes=()=>sql.prepare('select total_changes() n').get().n;
  const before=changes();
  assert.equal(await send({nav:'reload'}),204);
  assert.equal(await send({automated:true}),204);
  assert.equal(changes(),before);
  assert.equal(await send({actions:true,ownerTraffic:true}),204);
  assert.equal(sql.prepare('SELECT sum(opens) n FROM owner_counter_minutes').get().n,1);
  assert.equal(sql.prepare('SELECT sum(total) n FROM counts').get().n,5);
  assert.equal(sql.prepare('SELECT sum(opened) n FROM counts').get().n,2);
  assert.equal(sql.prepare("SELECT sum(views) n FROM detail_minutes WHERE nav='navigate'").get().n,2);
  assert.equal(sql.prepare('SELECT sum(raw) n FROM agent_minutes').get().n,2);
  assert.equal(today().day,day);
  assert.ok(today().lowAt && today().reserveAt);
  const fresh=await (await request('stats?hours=2&traffic=opens')).json();
  assert.equal(fresh.budget.mode,'reserve');
  assert.ok(Array.isArray(fresh.tools));
  t.mock.timers.tick(86400000);
  assert.equal(await send({nav:'reload'}),204);
  assert.equal(sql.prepare('SELECT sum(total) n FROM counts').get().n,6);
});

test('browser-day report counts eligible starts only and follows a later tool without storing the pair',async t=>{
  const {request,send,check,sql}=budgetSetup(t);
  const start={visitDay:'first',journey:'start',via:'duckduckgo.com',searchSource:'duckduckgo'};
  assert.equal((await request('visit-days',false)).status,401);
  await check();
  for(const extra of [{ownerTraffic:true},{automated:true},{nav:'history'},{nav:'reload'},{tool:'site'},{tool:'noticeguide'}]){
    const status=await send({...start,...extra});
    assert.ok([204,400].includes(status));
  }
  assert.deepEqual((await (await request('visit-days')).json()).days,[]);
  assert.equal(await send(start,{'Sec-GPC':'1'}),204);
  assert.equal(await send(start),204);
  assert.equal(await send({journey:'second',journeySource:'duckduckgo',tool:'namewaves'}),204);
  await check({rowsRead:4500000});
  assert.equal(await send({visitDay:'return',journey:'start'}),204);
  const report=await (await request('visit-days')).json();
  assert.equal(report.days.length,1);
  const [row]=report.days;
  assert.deepEqual([row.first,row.returning,row.starts,row.seconds,row.limited],[1,0,1,1,true]);
  assert.deepEqual(row.sources.duckduckgo,{starts:1,seconds:1});
  assert.doesNotMatch(JSON.stringify(report),/namewaves|atip|192\.0\.2/);
  assert.equal(sql.prepare("SELECT sum(opened) n FROM counts WHERE tool='atip'").get().n,4);
});
