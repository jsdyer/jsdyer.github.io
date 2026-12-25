import {upgradeTraffic} from './traffic-schema.mjs';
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
  upgradeTraffic(sql);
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

test('the traffic filter rebuilds reach, rankings, totals and coverage from unflagged loads only',async t=>{
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-24T11:20Z')});
  const {db,sql}=setup(t);
  const env={DB:db,TOOL_REACH_KEY:secret};
  const add=async(tool,agent,ip=addr,cf={country:'US',asn:16509})=>{
    const req=new Request(origin+'/event',{method:'POST',headers:{Origin:origin,'Content-Type':'text/plain',
      'CF-Connecting-IP':ip,'User-Agent':agent},
      body:JSON.stringify({type:'pageview',tool,via:'unknown',family:'Trusted',automation:false})});
    req.cf=cf;
    assert.equal((await worker.fetch(req,env)).status,204);
  };
  const date=new Date().toISOString().slice(0,10);
  sql.prepare("INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES(?,'atip','','','pageview',24)").run(date);
  const get=async q=>(await stats(db,new URL(origin+'/admin/stats?'+q),new Date(),secret)).body;
  const absent=await get('days=1&traffic=clear');
  assert.equal(absent.screening.measured,0);
  assert.equal(absent.totalViews,0);
  assert.equal(absent.screening.recorded,24);
  await add('atip','Googlebot/2.1');
  await add('atip','Mozilla/5.0');
  await add('atip','Mozilla/5.0');
  await add('cancon-atlas','Mozilla/5.0');
  await add('nightfinder','GPTBot/1.0','192.0.2.5');
  await add('site','bingbot');
  await add('site','Mozilla/5.0');
  await add('nightfinder','Mozilla/5.0','192.0.2.6',{botManagement:{verifiedBot:true}});
  const data=await get('days=1&traffic=clear');
  assert.deepEqual([data.totalViews,data.screening.measured,data.screening.included,data.screening.recorded],[4,8,4,32]);
  assert.deepEqual(data.tools.map(r=>[r.tool,r.views]),[['atip',2],['cancon-atlas',1],['site',1]]);
  assert.equal(data.breadth.total,1);
  assert.equal(data.breadth.rows.length,2);
  assert.equal(data.reach.find(r=>r.tool==='atip').estimate,1);
  assert.equal(data.daily[0].views,4);
  assert.deepEqual(data.cards,[]);
  for(const k of ['lifetime','countries','networks','automation','sources','botDays','audience'])assert.ok(!(k in data));
  const raw=await get('days=1');
  assert.equal(raw.totalViews,32);
  assert.deepEqual(raw.botDays.map(r=>r.family).sort(),['GPTBot','Googlebot','Unnamed verified bot']);
  assert.equal(raw.automation.declared,2);
  assert.equal(raw.automation.verified,1);
  assert.equal(raw.audience.measured,6);
  assert.equal(raw.audience.clear,3);
  assert.equal(raw.audience.unique.clear,1);
  assert.equal(raw.audience.canada,null);
  assert.equal(raw.audience.access,null);
  assert.equal(raw.audience.canadaAccess,null);
  assert.equal((await get('days=7&traffic=clear')).totalViews,4);
  assert.equal((await get('days=7')).audienceDays[0].clear,3);
  assert.equal((await get('days=7')).audience,undefined);
  const next=new Date(Date.now()+60000);
  const rolled=(await stats(db,new URL(origin+'/admin/stats?hours=24&traffic=clear'),next,secret)).body;
  assert.equal(rolled.hourly.at(-1).views,4);
  assert.equal(rolled.breadth.total,1);
  assert.equal(rolled.compare,false);
  assert.equal(rolled.screening.recorded,8);
  assert.equal(rolled.available_from,data.screening.began);
  assert.equal(rolled.breakdown[0].peak,2);
  for(const q of ['traffic=all','traffic=clear&traffic=clear','traffic=CA']){
    assert.equal((await stats(db,new URL(origin+'/admin/stats?hours=24&'+q),next,secret)).status,400);
  }
  const res=await worker.fetch(new Request(origin+'/admin/stats?traffic=clear&days=1'),env);
  assert.equal(res.status,401);
  assert.equal(res.headers.get('cache-control'),'no-store');
  const future=new Date(next.getTime()+3*86400000);
  for(const q of ['days=7','hours=48&traffic=clear'])await stats(db,new URL(origin+'/admin/stats?'+q),future,secret);
  for(const tbl of ['screened_minutes','screened_reach_minutes'])
    assert.equal(sql.prepare('SELECT count(*) n FROM '+tbl).get().n,0);
  assert.equal(sql.prepare('SELECT count(*) n FROM audience_days WHERE marks IS NOT NULL').get().n,0);
  assert.equal(sql.prepare('SELECT sum(total) n FROM screened_days').get().n,4);
});

test('the Canadian provider segment is day-wide, private until five estimated addresses, and never inferred from a network alone',async t=>{
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-24T11:20Z')});
  const {db,sql}=setup(t);
  const send=async(i,country='CA',asn=852,agent='Mozilla/5.0')=>{
    const req=new Request(origin+'/event',{method:'POST',headers:{Origin:origin,'Content-Type':'text/plain',
      'CF-Connecting-IP':'192.0.2.'+i,'User-Agent':agent},
      body:JSON.stringify({type:'pageview',tool:'atip',country:'CA',asn:812})});
    req.cf={country,asn};
    assert.equal((await worker.fetch(req,{DB:db,TOOL_REACH_KEY:secret})).status,204);
  };
  const read=async days=>(await stats(db,new URL(origin+'/admin/stats?days='+days),new Date(),secret)).body;
  for(let i=1;i<=4;i++)await send(i);
  await send(1);
  await send(2);
  await send(5,'US');
  await send(6,'CA',16509);
  await send(7,'CA',812,'OAI-SearchBot');
  const a=(await read(1)).audience;
  assert.deepEqual([a.measured,a.clear,a.access,a.canada,a.canadaAccess],[9,8,7,7,null]);
  assert.equal(a.unique.canadaAccess,null);
  assert.equal((await read(7)).audienceDays[0].canadaAccess,null);
  await send(8);
  const b=(await read(1)).audience;
  assert.equal(b.canadaAccess,7);
  assert.equal(b.unique.canadaAccess,5);
  assert.equal((await read(7)).audienceDays[0].canadaAccess,7);
  const rows=sql.prepare('SELECT * FROM audience_days').all();
  for(const r of rows)assert.deepEqual(Object.keys(r),['day','segment','views','occupied','marks']);
  for(const text of ['192.0.2.','Mozilla','atip','OAI-SearchBot',secret])assert.ok(!JSON.stringify(rows).includes(text));
  for(const key of ['marks','occupied','segment'])assert.ok(!JSON.stringify(b).includes(key));
});
