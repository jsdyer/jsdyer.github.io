import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {missingKind} from '../assets/missing-page.mjs';
import {matchesFilter} from '../admin/traffic-filter.mjs';
import {busyMinutes,detailSlice,asnReport} from '../admin/traffic-detail.mjs';
import {countrySummary} from '../admin/country-map.mjs';

const src=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker,stats}=await import('data:text/javascript;base64,'+
  Buffer.from(src+'\nexport {stats}').toString('base64'));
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
  const db={prepare(q){return {args:[],bind(...args){this.args=args;return this},
    run(){return {results:sql.prepare(q).all(...this.args)}},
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
  for(const [path,kind] of [['/bad','page'],['/.env','config'],['/wp-login.php','cms'],['/admin/','admin'],['/old.css','asset']])
    assert.equal(missingKind(path),kind);
  assert.equal(await send({type:'missing',kind:'config'}),204);
  assert.equal(await send({type:'missing',kind:'cms'},{'Sec-GPC':'1'}),204);
  assert.equal(await send({type:'missing',kind:'/not-retained'}),400);
  assert.equal(await send({},{},{},'/not-retained?secret=private'),404);
  assert.equal(await send(),204);
  t.mock.timers.tick(60000);
  const m=await read();
  assert.equal(m.totalViews,1);
  assert.deepEqual(m.diagnostics.anomalies.map(r=>r.kind).sort(),['404 · configuration path','Rejected event','Unknown route']);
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
