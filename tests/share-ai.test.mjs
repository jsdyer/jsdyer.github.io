import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {readSharingDays,groupSharing} from '../admin/sharing-model.mjs';
import {safeAiLanding} from '../metrics/ai-landing.mjs';

const source=readFileSync('services/cloudflare-visitor/worker.js','utf-8')+'\nexport {budgetSchema,exclusionSchema,exclusionTag};';
const {default:worker,budgetSchema,exclusionSchema,exclusionTag}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const launch=Date.parse('2027-01-02T23:59:00Z');
const example={service:'chatgpt',signal:'ref',tool:'processinghistory',path:'/processinghistory/records/ua/',eligible:true};
const secret='test-only';
const origin='https://coolcode.ca';
function setup(t){
  t.mock.timers.enable({apis:['Date'],now:launch});
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  db.exec(readFileSync('services/cloudflare-edge/schema.sql','utf-8'));
  db.exec(budgetSchema+';'+exclusionSchema+';');
  db.exec('CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT); CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client))');
  const DB={prepare(query){
    return {args:[],bind(...values){this.args=values;return this;},
      run(){return {results:db.prepare(query).all(...this.args)};},async all(){return this.run();},
      async first(field){const row=db.prepare(query).get(...this.args);return field?row?.[field]:row;}};
  },async batch(q){return q.map(s=>s.run());}};
  const env={DB,TOOL_REACH_KEY:secret};
  const send=async(data={},extra={},cf={country:'UA'},suffix='')=>{
    const request=new Request('https://api.coolcode.ca/share-ai'+suffix,{method:'POST',
      headers:{Origin:origin,'CF-Connecting-IP':'192.0.2.1','User-Agent':'Mozilla/5.0 Chrome/127.0','Content-Type':'text/plain',...extra},
      body:JSON.stringify('action' in data?data:{...example,...data})});
    Object.assign(request,{cf});
    const r=await worker.fetch(request,env);
    assert.equal(r.headers.get('cache-control'),'no-store');
    return {status:r.status,token:r.headers.get('x-coolcode-ai'),cors:r.headers.get('access-control-expose-headers')};
  };
  const get=async (auth=false)=>worker.fetch(new Request('https://api.coolcode.ca/admin/sharing?start=2027-01-01&end=2027-01-02',
    {headers:auth?{Origin:origin,Authorization:'Bearer test-ephemeral'}:{Origin:origin}}),env);
  return {send,get,db,rows:()=>db.prepare('select * from sharing_ai_counts').all()};
}

test('AI groups exclude owner, bots and privacy opt-outs. URLs and unlisted labels fail closed',async t=>{
  const {send,db,rows}=setup(t);
  for(const path of ['/admin/','/noticeguide/','/namewaves/users/','/namewaves/?p=private','/namewaves/#anything','//host/']){
    assert.ok(safeAiLanding(path)!==path);
    assert.equal((await send({path})).status,400);
  }
  for(const invalid of [{tool:'foo.invalid'},{service:'assume'},{eligible:0},{referrer:'chatgpt.com'},{signal:'conflict'},{action:'x'}])
    assert.equal((await send(invalid)).status,400);
  assert.equal((await send({}, {}, {}, '?x=y')).status,400);
  assert.equal((await send({},{Origin:'https://other.invalid'})).status,403);
  for(const headers of [{DNT:'1'},{'Sec-GPC':'1'},{'User-Agent':'GPTBot/1.0'}])assert.equal((await send({},headers)).token,null);
  assert.equal((await send({},{},{botManagement:{verifiedBot:true}})).token,null);
  db.prepare('INSERT INTO owner_traffic_exclusions VALUES(?,?,?,?,?)').run('rule',await exclusionTag(secret,'192.0.2.1'),4,launch,0);
  assert.equal((await send()).token,null);
  assert.equal(rows().length,0);
});

test('daily aggregate receipts count the first action in the landing group across midnight, never beyond eligibility',async t=>{
  const {send,rows}=setup(t);
  const {token,cors}=await send();
  assert.equal(cors,'X-CoolCode-AI');
  assert.match(token,/^[0-9a-f]{72}$/);
  assert.equal((await send({},{'CF-Connecting-IP':'192.0.2.5'})).token,token);
  assert.equal((await send({eligible:false})).token,null);
  const other=await send({signal:'tag'});
  assert.notEqual(other.token,token);
  t.mock.timers.tick(120000);
  await send({action:'f'.repeat(72)});
  await send({action:token},{DNT:'1'});
  assert.equal(rows().reduce((n,r)=>n+r.actions,0),0);
  for(let i=0;i<3;i++)await send({action:token});
  const item=rows().find(r=>r.signal==='ref');
  assert.deepEqual([item.day,item.opens,item.eligible,item.actions],['2027-01-02',3,2,2]);
  t.mock.timers.tick(1800000);
  await send({action:other.token});
  assert.equal(rows().find(r=>r.signal==='tag').actions,0);
});

test('eight services across the authenticated range, including a separate backfill and days without the main sample',async t=>{
  const {send,get,db}=setup(t);
  assert.equal((await get()).status,401);
  t.mock.method(globalThis,'fetch',async()=>Response.json({id:911357}));
  for(const service of ['chatgpt','claude','perplexity','gemini','copilot','grok','deepseek','mistral']){
    assert.equal((await send({service,signal:'both'})).status,204);
  }
  const sample={from:'2027-01-01T00:00:00Z',rows:[{service:'chatgpt',country:'LB',path:'/processinghistory/records/lb/',views:2}]};
  db.prepare('INSERT INTO edge_ai_sample_days VALUES (?,?,?)').run('2027-01-01',Date.parse('2027-01-02'),JSON.stringify(sample));
  const report=await (await get(true)).json();
  assert.equal(report.aiFirst,'2027-01-02',report.error);
  assert.equal(report.aiUnavailable,false);
  const days=readSharingDays(report,'2027-01-01','2027-01-02');
  assert.equal(days[0].aiSample[0].country,'LB');
  assert.equal(days[1].ai.length,8);
  assert.ok(days[1].ai.every(r=>r.country==='UA'&&r.opens===1&&r.signal==='both'));
  assert.ok(!JSON.stringify(report).includes('"code"'));
  const groups=groupSharing([],days);
  assert.equal(groups.length,8);
  assert.equal(groups.find(g=>g.domain==='chatgpt.com').ai.opens,1);
  db.exec('DROP TABLE edge_ai_sample_days');
  assert.equal((await (await get(true)).json()).aiUnavailable,true);
});

test('aggregate is optional in reserve and rate-limited independently from ordinary opens',async t=>{
  const {send,db,rows}=setup(t);
  db.prepare("INSERT INTO d1_budget_days(day,mode) VALUES('2027-01-02','reserve')").run();
  assert.equal((await send()).token,null);
  assert.equal(rows().length,0);
  db.exec('DELETE FROM d1_budget_days');
  for(let i=0;i<12;i++)assert.equal((await send()).status,204);
  assert.equal((await send()).status,429);
  assert.equal(rows()[0].opens,12);
});
