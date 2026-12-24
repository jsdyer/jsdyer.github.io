import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
const code=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker,stats,networkGroup,automationSignal,recordAutomation,readAutomation,readAutomationDays,
  recordOrigins,readOrigins}=await import('data:text/javascript;base64,'+
    Buffer.from(code+'\nexport {stats,networkGroup,automationSignal,recordAutomation,readAutomation,readAutomationDays,recordOrigins,readOrigins}').toString('base64'));
const secret='fixture secret only',addr='192.0.2.12',origin='https://coolcode.ca',day='2026-12-24';
function setup(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(`CREATE TABLE counts(day TEXT,tool TEXT,experiment TEXT,variant TEXT,type TEXT,total INTEGER,
    PRIMARY KEY(day,tool,experiment,variant,type));
    CREATE TABLE reports(status TEXT);
    CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT);
    CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client));`);
  const db={prepare(q){return {
    args:[],bind(...args){this.args=args;return this},
    run(){return {results:sql.prepare(q).all(...this.args)}},
    async first(field){const row=this.run().results[0];return field ? row?.[field] : row;}
  }},async batch(rows){return rows.map(s=>s.run())}};
  return {db,sql};
}
test('site and network metadata cannot promote a browser into automation',()=>{
  const check=(agent,verifiedBot)=>automationSignal({cf:{botManagement:{verifiedBot},asn:16509,country:'US'},
    headers:new Headers({'User-Agent':agent})});
  assert.deepEqual(check('Mozilla/5.0 Chrome/100.0'),[0,0,0,0]);
  assert.deepEqual(check('Mozilla/5.0 (Linux; Android 10; CUBOT X20) Chrome/100.0'),[0,0,0,0]);
  assert.deepEqual(check('Mozilla/5.0 Chrome/100.0',false),[1,0,0,0]);
  assert.deepEqual(check('HeadlessChrome/99 Googlebot/2.1',true),[1,1,0,0]);
  for(const agent of ['Googlebot/2.1','bingbot','DuckDuckBot/1.1','OAI-SearchBot/1.0','ChatGPT-User','ClaudeBot','facebookexternalhit/1.0','Slackbot-LinkExpanding 1.0','research-crawler','Applebot']){
    assert.deepEqual(check(agent,false),[1,0,1,0],agent);
  }
  for(const agent of ['Mozilla/5.0 HeadlessChrome/140','curl/9','Python-urllib/3.14','Playwright']){
    assert.deepEqual(check(agent),[0,0,0,1],agent);
  }
  assert.deepEqual([852,812,16509,14061,64550,null,'852',0].map(networkGroup),
    ['access','access','cloud','cloud','other','unknown','unknown','unknown']);
});
test('country labels require five same-day views, network counts stay separate',async t=>{
  const {db,sql}=setup(t);
  const add=(c,d=day,group='cloud')=>recordOrigins(db,d,c,group,secret);
  for(let i=0;i<4;i++)await add('CA');
  await add('CA','2026-12-25');
  for(const other of ['XX','T1','ZZ','GB-private',undefined])await add(other);
  await add('FR');
  const read=()=>readOrigins(db,day,'2026-12-25');
  assert.ok(sql.prepare('SELECT label FROM country_days').all().every(r=>r.label===''));
  assert.deepEqual((await read()).countries.map(r=>[r.code,r.views]),[['other',5],['unknown',5],['other',1]]);
  await add('CA',day,'access');
  const result=await read();
  assert.deepEqual(result.countries.map(r=>[r.day,r.code,r.views]),[[day,'CA',5],[day,'unknown',5],[day,'other',1],['2026-12-25','other',1]]);
  assert.deepEqual(result.networks.map(r=>[r.code,r.views]),[['cloud',10],['access',1],['cloud',1]]);
  for(const rows of Object.values(result))for(const row of rows)assert.deepEqual(Object.keys(row).sort(),['code','day','views']);
});
test('mixed addresses count once across midnight. Complete minutes, automatic expiry and durable daily totals',async t=>{
  const {db,sql}=setup(t);
  const add=(at,s,ip=addr)=>recordAutomation(db,new Date('2026-12-'+at+'Z'),ip,secret,s);
  const read=(at,h=48)=>{const end=Date.parse('2026-12-'+at+'Z')/60000;return readAutomation(db,end-60*h,end,end)};
  await add('22T04:02',[0,0,0,0]);
  await add('22T04:03',[0,0,1,0]);
  await add('23T02:50',[0,0,0,0]);
  await add('24T04:01',[1,1,0,0]);
  await add('24T04:02',[0,0,0,1]);
  await add('24T04:02',[1,0,0,0],'192.0.2.90');
  await add('24T04:03',[1,1,0,0],'192.0.2.91');
  assert.deepEqual(await read('24T04:03'),{measured:5,checked:2,verified:1,declared:1,automated:1,total:2,flagged:1});
  assert.equal((await read('24T04:04',1)).flagged,2);
  const rows=sql.prepare('SELECT * FROM automation_minutes').all();
  assert.deepEqual(Object.keys(rows[0]),['minute','measured','checked','verified','declared','automated','a','b','c']);
  for(const value of [addr,secret,'192.0.2.'])assert.ok(!JSON.stringify(rows).includes(value));
  assert.equal(await read('26T04:04'),null);
  assert.equal(sql.prepare('SELECT count(*) n FROM automation_minutes').get().n,0);
  assert.deepEqual((await readAutomationDays(db,day,day)).map(r=>({...r})),[
    {day,measured:4,checked:3,verified:2,declared:0,automated:1}]);
});
test('the actual event gate honors privacy, excludes non-tool events, ignores spoofed fields and keeps readings private',async t=>{
  const {db,sql}=setup(t),env={DB:db,TOOL_REACH_KEY:secret};
  const send=async(tool='cancon-atlas',type='pageview',headers={})=>{
    const req=new Request(origin+'/event',{method:'POST',headers:{Origin:origin,'Content-Type':'text/plain',
      'CF-Connecting-IP':addr,'User-Agent':'HeadlessChrome/130-private','CF-IPCountry':'GB',...headers},
      body:JSON.stringify({type,tool,experiment:'trial',variant:'a',country:'GB',asn:16509,verifiedBot:true})});
    req.cf={country:'CA',asn:812,longitude:'-123.456',asOrganization:'SecretProvider'};
    const work=[];
    const res=await worker.fetch(req,env,{waitUntil(p){work.push(p)}});
    assert.equal(res.status,204);
    await Promise.all(work);
  };
  for(const k of ['DNT','Sec-GPC'])await send(undefined,undefined,{[k]:'1'});
  await send('atip','impression');
  await send('site');
  for(let i=0;i<4;i++)await send();
  const report=async q=>(await stats(db,new URL(origin+'/admin/stats?'+q),new Date(),secret)).body;
  const today=await report('days=1');
  assert.equal(today.totalViews,5);
  assert.deepEqual(today.automation,{measured:4,checked:0,verified:0,declared:0,automated:4,total:1,flagged:1});
  assert.equal(today.countries[0].code,'CA');
  assert.equal(today.networks[0].code,'access');
  assert.equal(today.networks[0].views,5);
  assert.equal((await report('days=7')).automation,undefined);
  assert.equal((await report('hours=24')).countries,undefined);
  const recorded=['automation_days','automation_minutes','country_days','network_days'].map(k=>sql.prepare('SELECT * FROM '+k).all());
  for(const value of [addr,secret,'HeadlessChrome','SecretProvider','-123.456','16509','cancon-atlas','GB'])assert.ok(!JSON.stringify(recorded).includes(value));
  const res=await worker.fetch(new Request(origin+'/admin/stats?days=1'),env);
  assert.equal(res.status,401);
  assert.equal(res.headers.get('Cache-Control'),'no-store');
  sql.exec('DROP TABLE automation_minutes; CREATE TABLE automation_minutes(broken TEXT)');
  await send();
  const partial=await report('days=1');
  assert.equal(partial.totalViews,6);
  assert.equal(partial.automation,null);
  assert.equal(partial.networks[0].views,6);
});
