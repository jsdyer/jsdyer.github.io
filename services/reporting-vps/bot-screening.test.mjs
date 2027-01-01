import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {randomUUID,createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {readFileSync,writeFileSync,mkdtempSync,rmSync} from 'node:fs';
import {Store} from './store.mjs';
import {publicRoutes} from './public.mjs';
import {scheduler} from './server.mjs';
import preview from '../preview-counter/worker.mjs';

const read=file=>readFileSync(new URL(file,import.meta.url),'utf8');
const source=read('../cloudflare-visitor/worker.js')+'\nexport {vpsPlan,vpsMaintenance};';
const {vpsPlan,vpsMaintenance}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const schema=['SCHEMA','EMPTY'].map(k=>read('./seed.py').split('\n'+k+' = """')[1].split('"""')[0]).join('\n');
const sha=x=>createHash('sha256').update(x).digest('hex');
const minute=60000,home='aaaaaaaaaaaaaaaa';

async function fixture(t){
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2027-01-01T00:00:00Z')});
  t.mock.method(globalThis,'fetch',async url=>{
    if(url==='https://coolcode.ca/assets/site-page-ids.json')return Response.json([home]);
    throw Error('Offline fixture');
  });
  const dir=mkdtempSync(tmpdir()+'/screening-'),previous=globalThis.caches;
  const store=new Store(dir,'d'.repeat(64),true);
  t.after(()=>{
    store.close();
    rmSync(dir,{recursive:true,force:true});
    if(previous===undefined)delete globalThis.caches;else globalThis.caches=previous;
  });
  const db=dir+'/ready.sqlite',sql=new DatabaseSync(db);
  sql.exec(schema);
  sql.close();
  writeFileSync(db+'.checked.json',JSON.stringify({version:1,tables:75,verified:true,sha256:sha(readFileSync(db))}));
  await store.pump();
  writeFileSync(dir+'/reach','fixture-secret');
  writeFileSync(dir+'/reach.sha256',sha('fixture-secret'));
  // A D1 reserve flag in the frozen seed must not throttle local detection.
  store.db.exec("INSERT INTO d1_budget_days(day,mode) VALUES('2027-01-01','reserve')");
  const route=publicRoutes(store,dir,'https://intake.coolcode.ca/coolcode-intake/v1#'+'a'.repeat(64),vpsPlan,preview);
  const headers={'x-cc-peer':'104.16.1.1','cf-connecting-ip':'192.0.2.1','cf-ipcountry':'CA','x-cc-asn':'64500',
    'x-cc-verified':'false',origin:'https://coolcode.ca','user-agent':'Mozilla/5.0 Chrome/127.0'};
  const send=(extra={},options={})=>route('/event','POST',{...headers,'content-type':'text/plain;cc='+randomUUID(),...options},
    JSON.stringify({tool:'namewaves',type:'pageview',nav:'navigate',actions:true,...extra}));
  const page=async(...args)=>assert.equal((await send(...args)).status,204);
  const row=query=>({...store.db.prepare(query).get()});
  const total=async()=>await (await route('/total','GET',headers,'')).json();
  const review=scheduler(store,vpsMaintenance,dir);
  return {store,page,send,row,total,review};
}

test('direct intake keeps bot signals separate, protects country bins and screens the public counter',async t=>{
  const {store,page,send,row,total,review}=await fixture(t);
  assert.equal((await send({},{'x-cc-verified':undefined})).status,503);
  assert.equal((await send({},{'x-cc-asn':'unknown'})).status,503);
  assert.equal((await send({},{'x-cc-peer':'192.0.2.2','x-cc-verified':'true'})).status,403);
  assert.equal(store.total(),0);
  await page({},{'x-cc-verified':'true'});
  await page({},{'user-agent':'OAI-SearchBot/1.0'});
  await page({automated:true});
  await page({},{'user-agent':'Mozilla/5.0 HeadlessChrome/127.0'});
  assert.deepEqual(row('SELECT label,total FROM country_days'),{label:'',total:4});
  await page({},{'user-agent':'Mozilla/5.0 (Android; CUBOT X20; +https://example.org/Googlebot)'});
  await page({nav:'reload'});
  assert.deepEqual(row('SELECT label,total FROM country_days'),{label:'CA',total:6});
  assert.deepEqual(row('SELECT measured,checked,verified,declared,automated FROM automation_days'),
    {measured:6,checked:6,verified:1,declared:1,automated:2});
  assert.deepEqual(store.db.prepare('SELECT family,views,verified FROM bot_days ORDER BY family').all().map(Object.values),
    [['Headless browser',1,0],['OAI-SearchBot',1,0],['Unnamed verified bot',1,1],['WebDriver',1,0]]);
  assert.deepEqual(row('SELECT raw,clear,opens,reloads FROM asn_days WHERE asn=64500'),{raw:6,clear:2,opens:1,reloads:1});
  t.mock.timers.tick(15*minute);
  await review('timer');
  const counts=await total();
  assert.deepEqual([counts.views,counts.filtered.views,counts.opens.views],[6,2,1]);
});

test('local review removes a fast burst and a distributed crawl once, retaining original tool and homepage counts',async t=>{
  const {store,page,row,total,review}=await fixture(t);
  await page();
  await page({type:'tool-action',actions:undefined});
  t.mock.timers.tick(6*minute);
  for(let i=0;i<8;i++)await page({tool:'atip'},{'cf-connecting-ip':'192.0.2.'+(i+2)});
  t.mock.timers.tick(9*minute);
  await review('timer');
  assert.deepEqual(row('SELECT eligible,toolShort,kept FROM counter_snapshot'),{eligible:9,toolShort:8,kept:1});
  for(let i=0;i<25;i++){
    for(const [j,tool] of ['namewaves','domainsales','atip','site'].entries()){
      const n=4*i+j;
      await page(tool==='site'?{tool,page:home}:{tool},{'cf-connecting-ip':'192.0.2.'+(n+20),'x-cc-asn':String(64000+n)});
    }
    t.mock.timers.tick(minute);
  }
  // 00:45 UTC. The 00:15 snapshot must not suppress a local same-hour review.
  t.mock.timers.tick(5*minute);
  await review('timer');
  assert.equal(store.publish().reviewError,false);
  assert.equal(row('SELECT checked FROM counter_snapshot').checked,Date.now()/minute);
  assert.deepEqual(row('SELECT eligible,toolShort,toolDistributed,siteShort,siteDistributed,kept FROM counter_snapshot'),
    {eligible:109,toolShort:8,toolDistributed:75,siteShort:0,siteDistributed:25,kept:1});
  const {report,evidence}=row('SELECT report,evidence FROM distributed_reviews');
  const {opens,held,kept,keptActions,actionIps}=JSON.parse(report);
  assert.deepEqual([opens,held,kept,keptActions,actionIps],[84,83,1,1,1]);
  const claim=JSON.parse(evidence);
  assert.deepEqual([claim.opens,claim.networks,claim.tools.length],[75,75,3]);
  assert.equal(row('SELECT sum(total) n FROM traffic_open_days').n,109);
  for(const table of ['_cc_pulse','_cc_pulse_minutes'])assert.equal(row('SELECT sum(views) n FROM '+table).n,109);
  const counts=await total();
  assert.deepEqual([counts.views,counts.filtered.views,counts.opens.views],[109,109,1]);
});

test('crawler declarations stay distinct from provider range matches, unsupported clients and stale lists',async t=>{
  const {store,page,row}=await fixture(t);
  const ua={'user-agent':'OAI-SearchBot/1.0'};
  store.db.prepare('INSERT INTO crawler_lists VALUES(?,?,?,?)').run('search',Date.now()/minute,
    new Date().toISOString(),JSON.stringify(['192.0.2.0/24','2001:db8::/32']));
  // A declaration beyond byte 512 is still inside the shared Worker budget.
  await page({},{'user-agent':'Mozilla/5.0 '+'a'.repeat(550)+' '+ua['user-agent']});
  await page({},{...ua,'cf-connecting-ip':'2001:db8::ff'});
  await page({},{...ua,'cf-connecting-ip':'198.51.100.1'});
  await page({},{...ua,'cf-worker':'example.org'});
  await page({},{'user-agent':'ExampleBot/1.2'});
  store.db.exec('UPDATE crawler_lists SET fetched=fetched-1440');
  await page({},ua);
  assert.deepEqual(store.db.prepare('SELECT family,status,views FROM crawler_rollups ORDER BY family,status').all().map(Object.values),
    [['OAI-SearchBot','match',2],['OAI-SearchBot','outside',1],['OAI-SearchBot','unavailable',2],['Other crawler','unsupported',1]]);
  assert.deepEqual(row('SELECT declared,verified FROM automation_days'),{declared:6,verified:0});
});
