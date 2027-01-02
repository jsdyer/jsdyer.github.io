import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {createHash,randomUUID,createHmac} from 'node:crypto';
import {tmpdir} from 'node:os';
import {readFileSync,writeFileSync,rmSync,mkdtempSync,existsSync} from 'node:fs';
import {Store} from './store.mjs';
import {receiver,serve,scheduler,observeIntake} from './server.mjs';
import {publicRoutes} from './public.mjs';
import preview from '../preview-counter/worker.mjs';
import {d1,workload} from './sqlite.mjs';

const read=file=>readFileSync(new URL(file,import.meta.url),'utf8');
const schema=['SCHEMA','EMPTY'].map(k=>read('./seed.py').split('\n'+k+' = """')[1].split('"""')[0]).join('\n');
const source=read('../cloudflare-visitor/worker.js')+'\nexport {vpsPlan,drainVps,vpsMaintenance};';
const {default:worker,vpsPlan,drainVps,vpsMaintenance}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const keys={visitor:'a'.repeat(64),robot:'e'.repeat(64)},secret='d'.repeat(64);
const endpoint='https://intake.coolcode.ca/coolcode-intake/v1',origin='https://coolcode.ca';
const sha=x=>createHash('sha256').update(x).digest('hex');
function create(t){
  const dir=mkdtempSync(tmpdir()+'/reporting-');
  const store=new Store(dir,secret,true);
  t.after(()=>{store.close();rmSync(dir,{recursive:true,force:true});});
  return store;
}
function seed(store){
  const db=store.dir+'/ready.sqlite';
  const sql=new DatabaseSync(db);
  sql.exec(schema);
  sql.close();
  writeFileSync(db+'.checked.json',JSON.stringify({version:1,tables:75,verified:true,sha256:sha(readFileSync(db))}));
}
function sign(raw,key){
  const time=String(Date.now());
  return {'x-cc-time':time,'x-cc-signature':createHmac('sha256',key).update(time+'\n'+raw).digest('hex')};
}
test('signed HTTP protocol rejects unsigned, modified and wrong-role messages; probes never change counts',async t=>{
  const store=create(t),server=serve(store,keys);
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  t.after(()=>server.close());
  const url='http://127.0.0.1:'+server.address().port+'/coolcode-intake/v1';
  const send=(body,headers)=>fetch(url,{method:'POST',body,headers});
  const raw=JSON.stringify({v:1,op:'probe',id:randomUUID()});
  assert.equal((await send(raw,{})).status,403);
  assert.equal((await send(raw+' ',sign(raw,keys.robot))).status,403);
  for(const key of Object.values(keys))for(const duplicate of [false,true])
    assert.deepEqual(await (await send(raw,sign(raw,key))).json(),{ok:true,duplicate});
  const attack=JSON.stringify({v:1,op:'event'});
  assert.equal((await send(attack,sign(attack,keys.robot))).status,403);
  assert.equal(store.publish().firstDelivery,0);
});
test('durable inbox, promotion, interrupted receipt, rollback, authorization and backups',async t=>{
  const store=create(t);
  const event={limit:[1,'event','1'.repeat(32)],id:randomUUID(),
    items:[["INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES(?,?,?,?,?,1)",['2027-01-01','atip','','','pageview']]]};
  assert.equal(store.enqueue(event).duplicate,false);
  assert.equal(store.enqueue(event).duplicate,true);
  assert.equal(store.pending(),1);
  assert.equal(Buffer.from(store.inbox.prepare('SELECT payload FROM inbox').get().payload).includes('atip'),false);
  const old=store.inbox.prepare('SELECT payload FROM inbox').get().payload;
  seed(store);
  store.inbox.exec("CREATE TRIGGER test_crash BEFORE UPDATE ON inbox BEGIN SELECT RAISE(ABORT,'crash'); END");
  await assert.rejects(store.pump(),/crash/);
  assert.equal(store.total(),1);
  store.inbox.exec('DROP TRIGGER test_crash');
  await store.pump();
  assert.equal(store.total(),1);
  assert.equal(store.publish().applied,1);
  assert.equal(store.pending(),0);
  const copy=store.backup();
  const restart=new Store(copy,secret);
  assert.equal(restart.enqueue(event).duplicate,true);
  assert.equal(restart.total(),1);
  restart.close();
  for(const sql of ['ATTACH DATABASE ? AS injected','PRAGMA database_list','SELECT * FROM _cc_receipts',"SELECT load_extension('x')"])
    await assert.rejects(store.batch([[sql,[]]]));
  for(const sql of ['SELECT * FROM counts','WITH q AS (SELECT 1) DELETE FROM counts','SELECT * FROM owner_traffic_exclusions'])
    await assert.rejects(store.batch([[sql,[]]],true));
  await store.batch([['SELECT * FROM traffic_open_minutes',[]],['SELECT * FROM json_each(?)',['[]']]],true);
  assert.ok(old.length);
  store.enqueue({...event,id:randomUUID(),items:[["UPDATE counts SET total=444",[]],['INSERT INTO no_such_table VALUES(1)',[]]]});
  await assert.rejects(store.pump());
  assert.equal(store.pending(),1);
  assert.equal(store.total(),1);
  assert.equal(store.ready(),false);
});
test('large replay savepoint survives automatic rollbacks on both databases and counts once',async t=>{
  assert.match(read('./Dockerfile'),/^ENV SQLITE_TMPDIR=\/data$/m);
  const store=create(t);
  // Modify enough existing pages inside the receipt savepoint to spill its
  // statement journal, even on the first delivery after a large seed.
  store.enqueue({id:randomUUID(),limit:[1,'event','1'.repeat(32)],items:[
    ['UPDATE spill SET data=zeroblob(3951)',[]],
    ['INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES(?,?,?,?,?,1)',
      ['2027-01-01','atip','','','pageview']]
  ]});
  seed(store);
  store.load();
  store.db.exec(`CREATE TABLE spill(id INTEGER PRIMARY KEY,data BLOB);
    WITH RECURSIVE seq(x) AS (VALUES(1) UNION ALL SELECT x+1 FROM seq WHERE x<250)
    INSERT INTO spill SELECT x,zeroblob(3950) FROM seq;
    CREATE TRIGGER report_error BEFORE INSERT ON counts BEGIN SELECT RAISE(ROLLBACK,'failed report'); END`);
  await assert.rejects(store.pump(),/failed report/);
  assert.equal(store.db.isTransaction,false);
  assert.equal(store.db.prepare('SELECT max(length(data)) n FROM spill').get().n,3950);
  assert.equal(store.db.prepare('SELECT count(*) n FROM _cc_receipts').get().n,0);
  assert.equal(store.total(),0);
  assert.equal(store.pending(),1);
  store.db.exec('DROP TRIGGER report_error');
  store.inbox.exec("CREATE TRIGGER inbox_error BEFORE UPDATE ON inbox BEGIN SELECT RAISE(ROLLBACK,'failed acknowledgement'); END");
  await assert.rejects(store.pump(),/failed acknowledgement/);
  assert.equal(store.inbox.isTransaction,false);
  assert.equal(store.total(),1);
  assert.equal(store.pending(),1);
  store.inbox.exec('DROP TRIGGER inbox_error');
  await store.pump();
  assert.equal(store.db.prepare('SELECT min(length(data)) n FROM spill').get().n,3951);
  assert.equal(store.total(),1);
  assert.equal(store.state().applied,1);
  assert.equal(store.ready(),true);
});
test('real Worker, encrypted outage retry, seed, local browser deduplication, Admin and scheduled screening agree',async t=>{
  const store=create(t),receive=receiver(store,keys,scheduler(store,vpsMaintenance,store.dir));
  const edge=new DatabaseSync(':memory:');
  edge.exec(schema+'CREATE TABLE reports(id TEXT,status TEXT);');
  t.after(()=>edge.close());
  const env={DB:d1(edge),TOOL_REACH_KEY:'fixture-secret',REPORTING_VPS:endpoint+'#'+keys.visitor};
  let calls=0,drop=true;
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2027-01-01T00:00:00Z')});
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    if(url==='https://api.github.com/user')return Response.json({id:911357});
    if(url!==endpoint)return new Response(null,{status:503});
    calls++;
    assert.ok(!init.body.includes('192.0.2.')&&!init.body.includes('fixture-secret'));
    let ack;
    try{ack=await receive(new Headers(init.headers),init.body);}
    catch(err){console.error(err.message,JSON.parse(init.body).items?.map(i=>i[0].slice(0,35)).slice(0,4)); throw err;}
    if(drop)throw Error('Response lost after commit');
    return Response.json(ack);
  });
  const page={tool:'namewaves',type:'pageview',nav:'navigate',actions:true};
  async function send(extra={},ip=1){
    const request=new Request(origin+'/event',{method:'POST',body:JSON.stringify({...page,...extra}),
      headers:{Origin:origin,'User-Agent':'Mozilla/5.0 Chrome/127.0','CF-Connecting-IP':'192.0.2.'+ip}});
    request.cf={country:'CA',asn:64500};
    assert.equal((await worker.fetch(request,env)).status,204);
  }
  await send();
  assert.equal(store.pending(),1);
  assert.equal(edge.prepare('SELECT count(*) n FROM vps_event_outbox').get().n,1);
  drop=false;
  assert.equal(await drainVps(env),true);
  assert.equal(store.publish().duplicates,2);
  assert.equal(edge.prepare('SELECT count(*) n FROM counts').get().n,0);
  seed(store);
  await store.pump();
  await send({type:'tool-action',actions:undefined});
  await send({tool:'site'});
  await send({automated:true});
  await send({nav:'reload'});
  t.mock.timers.tick(6*60000);
  for(let i=0;i<8;i++)await send({tool:'atip'},i+10);
  t.mock.timers.tick(9*60000);
  calls=0;
  await worker.scheduled({cron:'*/15 * * * *'},env);
  t.diagnostic('Scheduled reporting HTTPS calls '+calls);
  assert.ok(calls<30);
  assert.equal(store.total(),12);
  assert.equal(edge.prepare('SELECT views FROM public_page_totals').get().views,12);
  assert.equal(edge.prepare('SELECT kept FROM counter_snapshot').get().kept,2);
  assert.equal(edge.prepare('SELECT count(*) n FROM counts').get().n,0);
  const admin=await worker.fetch(new Request(origin+'/admin/growth?days=1',{headers:{Authorization:'Bearer fixture-owner'}}),env);
  assert.equal(admin.status,200);
  const {rows:[r]}=await admin.json();
  assert.deepEqual([r.opens,r.held,r.kept,r.keptActions],[9,8,1,1]);
  for(const path of ['stats?hours=1','visit-days','search-referrals','ranking-history?tool=atip&window=48h&days=30','tool-activity','old-web','incidents']){
    calls=0;
    const resp=await worker.fetch(new Request(origin+'/admin/'+path,{headers:{Authorization:'Bearer fixture-owner'}}),env);
    t.diagnostic(path+' '+resp.status+' calls '+calls);
    assert.ok(resp.status===200 && calls<50,path);
  }
  const prior=globalThis.caches;
  t.after(()=>{if(prior===undefined)delete globalThis.caches;else globalThis.caches=prior;});
  const browser=publicRoutes(store,store.dir,env.REPORTING_VPS,vpsPlan,preview);
  const h={'x-cc-peer':'104.16.1.1','cf-connecting-ip':'192.0.2.20','cf-ipcountry':'CA','x-cc-asn':'64500','x-cc-verified':'false',origin,
    'user-agent':'Mozilla/5.0 Chrome/127.0','content-type':'text/plain;cc='+randomUUID()};
  const direct=(headers=h)=>browser('/event','POST',headers,JSON.stringify(page));
  assert.equal((await direct({...h,'x-cc-peer':'192.0.2.1'})).status,403);
  assert.equal((await direct()).status,503);
  writeFileSync(store.dir+'/reach',env.TOOL_REACH_KEY);
  assert.equal((await direct({...h,dnt:'1'})).status,204);
  assert.equal(store.total(),12);
  assert.equal((await direct()).status,204);
  assert.equal((await direct()).status,204);
  assert.equal(store.total(),13);
  assert.equal(store.db.prepare('SELECT sum(views) v FROM _cc_stat_seconds').get().v,13);
  for(const [type,field] of [['pageview','total'],['opened','opened'],['included','included'],['refreshed','refreshed'],['known','known'],['screened','screened']]){
    const sum=store.db.prepare("SELECT sum("+field+") v FROM count_minutes WHERE type='pageview'").get().v;
    assert.equal(store.db.prepare("SELECT sum(views) v FROM _cc_stat_minutes WHERE type=?").get(type).v,sum,type);
  }
  for(const [type,field] of [['action-enabled','opens'],['first-action','measured']]){
    const sum=store.db.prepare("SELECT sum("+field+") v FROM action_reach_minutes").get().v;
    assert.ok(sum>0);
    assert.equal(store.db.prepare("SELECT sum(views) v FROM _cc_stat_minutes WHERE type=?").get(type).v,sum,type);
  }
  for(const table of ['_cc_pulse','_cc_pulse_minutes'])assert.equal(store.db.prepare('SELECT sum(views) v FROM '+table).get().v,13);
  t.mock.timers.tick(15*60000);
  calls=0;
  await worker.scheduled({cron:'*/15 * * * *'},env);
  t.diagnostic('With local key HTTPS calls '+calls);
  assert.ok(calls<8);
  assert.equal(store.publish().reviewError,false);
  assert.equal((await (await browser('/total','GET',h,'')).json()).views,13);
});

test('diagnostic uses only scratch databases, including with a WAL and a blocked delivery',async t=>{
  const {diagnose}=await import('./diagnose.mjs');
  const store=create(t),key=store.dir+'/test-key';
  writeFileSync(key,secret);
  const run=async ok=>{
    const lines=[];
    assert.equal(await diagnose(store.dir,key,row=>lines.push(row)),ok,JSON.stringify(lines));
    assert.doesNotMatch(JSON.stringify(lines),/private_input|INSERT|SELECT|ddddddddddd|secret_event/);
    return lines;
  };
  const limit=[1,'event','1'.repeat(32)];
  const items=[['INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES(?,?,?,?,?,1)',
    ['2027-01-01','private_input','','','pageview']]];
  store.enqueue({id:randomUUID(),limit,items});
  seed(store);
  const marker=store.dir+'/ready.sqlite.checked.json';
  const original=readFileSync(marker);
  writeFileSync(marker,'{}');
  assert.equal((await run(false)).at(-1).reason,'Unverified database');
  writeFileSync(marker,original);
  assert.equal((await run(true)).at(-1).actual,1);
  assert.equal(store.state().phase,'capture');
  assert.equal(existsSync(store.dir+'/reports.sqlite'),false);
  assert.equal(store.pending(),1);
  store.enqueue({id:randomUUID(),limit,items:[['INSERT INTO secret_event VALUES(?)',['private_input']]]});
  await assert.rejects(store.pump());
  const status=readFileSync(store.dir+'/status.json');
  const error=(await run(false)).at(-1);
  assert.equal(error.reason,'no such table');
  assert.equal(error.stage,'replay');
  assert.equal(error.statement.table,'other');
  assert.equal(store.state().phase,'replaying');
  assert.equal(store.total(),1);
  assert.equal(store.pending(),1);
  assert.deepEqual(readFileSync(store.dir+'/status.json'),status);
});

test('isolated one-minute outage, lost acknowledgements, replay after restart and queue budget',async t=>{
  const store=create(t);
  seed(store);
  await store.pump();
  const edge=new DatabaseSync(':memory:');
  // The production outage store starts with just the two public snapshots.
  // Omit the old DB binding entirely, even for the scheduled replay.
  edge.exec(schema.split('\n').filter(line=>/^CREATE TABLE (public_page_totals|counter_snapshot)\(/.test(line)).join('\n'));
  const file=store.dir+'/operations.sqlite';
  const ops=new DatabaseSync(file);
  ops.exec(schema);
  ops.exec('CREATE TABLE IF NOT EXISTS reports(id TEXT);CREATE TABLE IF NOT EXISTS edge_days(n);');
  ops.close();
  writeFileSync(file+'.checked.json',JSON.stringify({version:1,verified:true,source:'b'.repeat(64)}));
  t.after(()=>edge.close());
  const env={STORAGE_MODE:'vps',OUTAGE:d1(edge),TOOL_REACH_KEY:'fixture-secret',REPORTING_VPS:endpoint+'#'+keys.visitor};
  const start=Date.parse('2027-01-01T12:14:00Z');
  t.mock.timers.enable({apis:['Date'],now:start});
  writeFileSync(store.dir+'/reach',env.TOOL_REACH_KEY);
  writeFileSync(store.dir+'/reach.sha256',sha(env.TOOL_REACH_KEY));
  const old=globalThis.caches;
  t.after(()=>{if(old===undefined)delete globalThis.caches;else globalThis.caches=old;});
  const browser=publicRoutes(store,store.dir,env.REPORTING_VPS,vpsPlan,preview);
  const page=JSON.stringify({tool:'atip',type:'pageview',nav:'navigate'});
  const headers={'x-cc-peer':'104.16.1.1','cf-connecting-ip':'192.0.2.20','cf-ipcountry':'CA','x-cc-asn':'64500','x-cc-verified':'false',origin,'user-agent':'Mozilla/5.0 Chrome/127.0'};
  const h=id=>({...headers,'content-type':'text/plain;cc='+id});
  const direct=id=>browser('/event','POST',h(id),page);
  const backup=async(id,overrides={},bindings=env)=>{
    const req=new Request(origin+'/event-backup',{method:'POST',headers:{...h(id),...overrides},body:page});
    req.cf={country:'CA',asn:64500};
    return (await worker.fetch(req,bindings)).status;
  };
  let live=false,loseAck=false,badAck=false;
  const receive=receiver(store,keys,scheduler(store,vpsMaintenance,store.dir));
  let batches=0;
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    if(url!==endpoint||!live)return new Response(null,{status:503});
    const payload=JSON.parse(init.body);
    const ack=await receive(new Headers(init.headers),init.body);
    if(payload.op==='events'){
      batches++;
      if(loseAck)throw Error('lost batch acknowledgement');
      if(badAck)return Response.json({ids:ack.ids.slice(1)});
    }
    return Response.json(ack,{status:ack.limited?429:200});
  });
  const lost=randomUUID(),fresh=randomUUID();
  assert.equal((await direct(lost)).status,204);
  assert.equal(store.total(),1);
  assert.equal(await backup('bad'),400);
  assert.equal(await backup(fresh,{origin:'https://example.org'}),403);
  assert.equal(await backup(fresh,{}, {...env,REPORTING_VPS:null}),503);
  assert.equal(await backup(fresh,{'sec-gpc':'1'}),204);
  assert.equal(edge.prepare("SELECT 1 FROM sqlite_schema WHERE name='vps_event_outbox'").get(),undefined);
  // The extended drill fills the actual admission budget across five
  // synthetic clients. Each stays below the normal per-client threshold.
  const volume=process.env.CC_TEST_FULL_OUTAGE==='1'?1000:18;
  let index=0;
  for(const id of [lost,fresh,...Array.from({length:volume-2},()=>randomUUID())]){
    headers['cf-connecting-ip']='192.0.2.'+(20+Math.floor(index++/200));
    assert.equal(await backup(id),202);
  }
  const queued=()=>edge.prepare('SELECT count(*) n FROM vps_event_outbox').get().n;
  assert.equal(queued(),volume);
  const ciphertext=edge.prepare('SELECT sealed FROM vps_event_outbox LIMIT 1').get().sealed;
  assert.ok(!Buffer.from(ciphertext).includes('pageview'));
  assert.equal(store.total(),1);
  assert.equal(edge.prepare("SELECT count(*) n FROM sqlite_schema WHERE name='counts'").get().n,0);
  assert.equal(await drainVps(env),false);
  assert.equal(queued(),volume);
  assert.equal(edge.prepare('SELECT admissions FROM vps_outage_days').get().admissions,volume);
  if(volume<1000)edge.exec('UPDATE vps_outage_days SET admissions=1000');
  assert.equal(await backup(randomUUID()),503);
  assert.equal(queued(),volume);
  t.mock.timers.tick(60000);
  live=loseAck=true;
  await assert.rejects(drainVps(env,true),/lost batch/);
  assert.equal(queued(),volume);
  loseAck=false;
  badAck=true;
  await assert.rejects(drainVps(env,true),/Incomplete replay/);
  assert.equal(queued(),volume);
  badAck=false;
  for(let left=volume;left>64;left-=64){
    await assert.rejects(worker.scheduled({cron:'*/15 * * * *'},env),/still pending/);
    assert.equal(queued(),left-64);
    t.mock.timers.tick(900000);
  }
  await worker.scheduled({cron:'*/15 * * * *'},env);
  assert.equal(queued(),0);
  assert.equal(batches,2+Math.ceil(volume/16));
  assert.deepEqual(edge.prepare("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name").all().map(x=>x.name),
    ['counter_snapshot','public_page_totals','vps_event_outbox','vps_outage_days']);
  assert.equal(edge.prepare('SELECT views FROM public_page_totals WHERE id=1').get().views,volume);
  assert.equal(store.total(),volume);
  assert.equal(store.pending(),0);
  assert.equal(store.state().applied,volume);
  assert.equal(store.db.prepare('SELECT count(*) n FROM _cc_receipts').get().n,volume);
  assert.equal(store.db.prepare('SELECT sum(views) n FROM _cc_pulse WHERE second=?').get(start/1000).n,volume);
  assert.equal((await direct(fresh)).status,204);
  assert.equal(await backup(lost),204);
  assert.equal(store.total(),volume);
  assert.equal(queued(),0);
  const restart=new Store(store.backup(),secret);
  try{assert.equal(restart.total(),volume);assert.equal(restart.ready(),true);}finally{restart.close();}
});

test('only the verified owner can fetch the aggregate VPS overview, including while the host is down',async t=>{
  const store=create(t),receive=receiver(store,keys);
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  const env={DB:d1(db),REPORTING_VPS:endpoint+'#'+keys.visitor};
  let owner=123,online=true,calls=0;
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    if(url==='https://api.github.com/user')return Response.json({id:owner});
    assert.equal(url,endpoint);
    assert.deepEqual(JSON.parse(init.body),{v:1,op:'overview'});
    calls++;
    if(!online)throw Error('connection refused');
    return Response.json(await receive(new Headers(init.headers),init.body));
  });
  const path=origin+'/admin/vps';
  const get=(extra='')=>worker.fetch(new Request(path+extra,{headers:{Authorization:'Bearer fixture-owner'}}),env);
  assert.equal((await worker.fetch(new Request(path),env)).status,401);
  assert.equal((await get()).status,403);
  assert.equal(calls,0);
  owner=911357;
  assert.equal((await get('?sql=hidden')).status,400);
  const response=await get(),data=await response.json();
  assert.equal(response.status,200);
  assert.match(response.headers.get('Cache-Control'),/no-store/);
  assert.equal(data.state,'connected');
  assert.equal(data.edge.pending,0);
  assert.equal(data.report.phase,'capture');
  assert.equal(calls,1);
  const raw=JSON.stringify({v:1,op:'overview'});
  await assert.rejects(receive(new Headers(sign(raw,keys.robot)),raw),{status:403});
  db.exec('CREATE TABLE vps_event_outbox(created,id);INSERT INTO vps_event_outbox VALUES(42,1)');
  online=false;
  const down=await (await get()).json();
  assert.equal(down.state,'unreachable');
  assert.deepEqual(down.edge,{pending:1,oldest:42});
  assert.equal(down.report,null);
});

test('private browser errors aggregate across direct and outage delivery, never as activity or pageviews',async t=>{
  const {overview}=await import('./overview.mjs');
  const store=create(t);
  seed(store);
  await store.pump();
  const edge=new DatabaseSync(':memory:');
  edge.exec(schema);
  t.after(()=>edge.close());
  const env={DB:d1(edge),TOOL_REACH_KEY:'fixture-secret',REPORTING_VPS:endpoint+'#'+keys.visitor};
  const start=Date.parse('2027-01-30T15:00:00Z');
  t.mock.timers.enable({apis:['Date'],now:start});
  writeFileSync(store.dir+'/reach',env.TOOL_REACH_KEY);
  writeFileSync(store.dir+'/reach.sha256',sha(env.TOOL_REACH_KEY));
  const old=globalThis.caches;
  t.after(()=>{if(old===undefined)delete globalThis.caches;else globalThis.caches=old;});
  const browser=publicRoutes(store,store.dir,env.REPORTING_VPS,vpsPlan,preview);
  const issue={type:'browser-error',tool:'headlinevault',source:'app.mjs',kind:'TypeError',
    via:'error',line:21,column:7,consent:true,automated:false};
  const h=id=>({'x-cc-peer':'104.16.1.1','cf-connecting-ip':'192.0.2.20','cf-ipcountry':'CA','x-cc-asn':'64500',
    'x-cc-verified':'false',origin,'user-agent':'Mozilla/5.0 Chrome/127.0','content-type':'text/plain;cc='+id});
  const direct=async (diff={},id=randomUUID(),extra={})=>
    (await browser('/event','POST',{...h(id),...extra},JSON.stringify({...issue,...diff}))).status;
  for(const diff of [{message:'private'},{stack:'private'},{tool:'noticeguide'},{tool:'pwncheck-kanon'},
    {tool:'unknown/private'},{via:'load'},{kind:'bad'},{source:'private.js'},{line:0},{column:1e7},
    {consent:false},{consent:undefined},{automated:1}])assert.equal(await direct(diff),400);
  for(const priv of ['dnt','sec-gpc'])assert.equal(await direct({},randomUUID(),{[priv]:'1'}),204);
  const errors=()=>overview(store).browserErrors;
  assert.equal(errors().ranges.today.events,0);
  assert.equal(store.pending(),0);
  const first=randomUUID();
  assert.equal(await direct({},first),204);
  assert.equal(await direct({},first),204);
  assert.equal(errors().ranges.today.events,1);
  assert.equal(await direct({automated:true}),204);
  assert.equal(await direct({tool:'site',via:'rejection'},randomUUID(),{'x-cc-verified':'true'}),204);
  const today=errors().ranges.today;
  assert.deepEqual([today.events,today.groups,today.automated],[3,2,2]);
  assert.deepEqual({...today.rows[0]},{tool:'headlinevault',source:'app.mjs',kind:'TypeError',
    via:'error',line:21,column:7,events:2,automated:1,first:start,last:start});
  assert.equal(edge.prepare("SELECT 1 FROM sqlite_schema WHERE name IN ('browser_error_days','vps_event_outbox')").get(),undefined);
  let live=false;
  const receive=receiver(store,keys);
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    if(url!==endpoint||!live)return new Response(null,{status:503});
    return Response.json(await receive(new Headers(init.headers),init.body));
  });
  t.mock.timers.tick(86400000);
  for(const id of [first,randomUUID()]){
    const req=new Request(origin+'/event-backup',{method:'POST',headers:h(id),body:JSON.stringify(issue)});
    assert.equal((await worker.fetch(req,env)).status,202);
  }
  assert.equal(edge.prepare('SELECT count(*) n FROM vps_event_outbox').get().n,2);
  live=true;
  assert.equal(await drainVps(env,true),true);
  await store.pump();
  assert.equal(edge.prepare('SELECT count(*) n FROM vps_event_outbox').get().n,0);
  assert.equal(errors().ranges.today.events,1);
  assert.equal(errors().ranges[7].events,4);
  assert.equal(errors().ranges[7].rows[0].first,start);
  assert.equal(errors().ranges[7].rows[0].last,Date.now());
  assert.equal(store.total(),0);
  assert.equal(store.db.prepare('SELECT count(*) AS n FROM _cc_pulse').get().n,0);
  t.mock.timers.tick(7*86400000);
  assert.equal(errors().ranges[7].events,0);
  assert.equal(errors().ranges[30].events,4);
  t.mock.timers.tick(22*86400000);
  await scheduler(store,async()=>{},store.dir)('timer');
  assert.equal(store.db.prepare('SELECT sum(events) AS n FROM browser_error_days').get().n,1);
  for(let line=1;line<=102;line++)assert.equal(await direct({line}),204);
  const many=errors().ranges.today;
  assert.deepEqual([many.events,many.groups,many.rows.length],[102,102,100]);
  const end=Date.now()/60000;
  for(const [minute,bot,n] of [[end-61,'stale',2],[end-60,'WebDriver',3],[end-1,'unclassified',4],[end,'now',7]])
    store.db.prepare("INSERT INTO _cc_pulse_minutes VALUES(?,'atip','navigate',?,?)").run(minute,bot,n);
  assert.deepEqual(JSON.parse(JSON.stringify(overview(store).botActivity)),
    {views:7,flagged:3,top:[{family:'WebDriver',views:3}],end:Date.now()});
});

test('minute totals include small counts without importing private dimensions or inferring earlier uptime',async t=>{
  const store=create(t);
  seed(store);
  await store.pump();
  const db=store.db;
  db.exec(`DROP TABLE _cc_stat_minutes; DROP TABLE _cc_stat_seconds;
    INSERT INTO count_minutes(minute,tool,experiment,variant,type,total) VALUES
      (5,'atip','private','a','pageview',2),(5,'atip','private','b','pageview',4);
    INSERT INTO _cc_pulse VALUES(356,'atip','reload','a',2),(356,'atip','navigate','b',4);
    INSERT INTO action_reach_minutes(minute,tool,measured) VALUES(5,'atip',1)`);
  for(let i=0;i<2;i++){
    const restored=new Store(store.dir,secret);
    restored.close();
    assert.deepEqual(db.prepare('SELECT * FROM _cc_stat_minutes ORDER BY type').all().map(x=>({...x})),[
      {minute:5,tool:'atip',type:'first-action',views:1},{minute:5,tool:'atip',type:'pageview',views:6}]);
    assert.deepEqual({...db.prepare('SELECT * FROM _cc_stat_seconds').get()},{second:356,views:6});
  }
  assert.equal(db.prepare('SELECT count(*) n FROM robot_minute_health').get().n,0);
  for(let i=60;i<72;i++){
    store.error=i===65?'paused':null;
    observeIntake(store,i*10000);
    observeIntake(store,i*10000+1000);
  }
  const read=await store.batch([['SELECT minute FROM robot_minute_health WHERE mask=63',[]]],true);
  assert.deepEqual(read.results[0].results.map(x=>x.minute),[11]);
  await assert.rejects(store.batch([['SELECT * FROM _cc_stat_minutes',[]]],true));
});

test('private history validates a single bounded range and never reaches the D1 binding',async t=>{
  const store=create(t),receive=receiver(store,keys);
  store.meter=workload(store);
  const env={DB:{},REPORTING_VPS:endpoint+'#'+keys.visitor};
  let calls=0;
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    if(url==='https://api.github.com/user')return Response.json({id:911357});
    assert.equal(url,endpoint);
    assert.deepEqual(JSON.parse(init.body),{v:1,op:'history',range:'1h'});
    calls++;
    return Response.json(await receive(new Headers(init.headers),init.body));
  });
  const path=origin+'/admin/vps?history=';
  const get=range=>worker.fetch(new Request(path+range,{headers:{Authorization:'Bearer fixture-owner'}}),env);
  assert.equal((await worker.fetch(new Request(path+'1h'),env)).status,401);
  for(const value of ['bad','24h&history=1h','1h&sql=x'])assert.equal((await get(value)).status,400);
  assert.equal(calls,0);
  const raw=JSON.stringify({v:1,op:'history',range:'1h'});
  await assert.rejects(receive(new Headers(sign(raw,keys.robot)),raw),{status:403});
  const response=await get('1h');
  assert.equal(response.status,200);
  assert.match(response.headers.get('Cache-Control'),/no-store/);
  assert.equal((await response.json()).range,'1h');
  assert.equal(calls,1);
});

test('signed operations stay separate from reporting and allow RobotWatch only completed summaries',async t=>{
  const store=create(t);
  seed(store);
  await store.pump();
  assert.ok(store.ready());
  const file=store.dir+'/operations.sqlite';
  const request=receiver(store,keys);
  function call(role,body){
    const raw=JSON.stringify({v:1,...body});
    return request(new Headers(sign(raw,keys[role])),raw);
  }
  const batch={op:'operations',items:[["INSERT INTO reports(id) VALUES(?)",['one']],['SELECT id FROM reports',[]]]};
  await assert.rejects(call('visitor',batch),/missing or invalid/);
  assert.equal(existsSync(file),false);
  const db=new DatabaseSync(file);
  db.exec(`CREATE TABLE edge_days(day TEXT,until_ms INTEGER,limited INTEGER,packed TEXT,published TEXT);
    CREATE TABLE reports(id TEXT PRIMARY KEY); CREATE TABLE limits(n); CREATE TABLE salts(n); CREATE TABLE crawler_lists(n);
    INSERT INTO edge_days VALUES ('2026-12-30',1798675200000,0,'packed','public');`);
  db.prepare("UPDATE edge_days SET until_ms=?").run(Date.parse('2026-12-31T00:00:00Z'));
  db.close();
  await assert.rejects(call('visitor',batch),/missing or invalid/);
  writeFileSync(file+'.checked.json',JSON.stringify({version:1,verified:true,source:'b'.repeat(64)}));
  const reply=await call('visitor',batch);
  assert.deepEqual(reply.results.map(r=>r.meta.changes),[1,0]);
  assert.equal(reply.results[1].results[0].id,'one');
  await assert.rejects(call('robot',batch));
  await assert.rejects(call('visitor',{op:'operations',items:[['SELECT * FROM _cc_base',[]]]}));
  await assert.rejects(call('visitor',{op:'operations',items:[['SELECT * FROM counts',[]]]}));
  await assert.rejects(call('robot',{op:'edge-summary',day:'2026-02-31'}));
  const summary=await call('robot',{op:'edge-summary',day:'2026-12-30'});
  assert.equal(summary.result.packed,'packed');
  await call('visitor',{op:'operations',items:[['UPDATE edge_days SET limited=1',[]]]});
  assert.equal((await call('robot',{op:'edge-summary',day:'2026-12-30'})).result,null);
  assert.ok(existsSync(store.backup()+'/operations.sqlite'));
});

test('VPS-only operations, read-only fence, isolated fallback and queue drain never touch old DB',async t=>{
  const store=create(t);
  seed(store);
  await store.pump();
  const file=store.dir+'/operations.sqlite';
  const db=new DatabaseSync(file);
  db.exec(schema);
  db.exec('CREATE TABLE IF NOT EXISTS reports(id TEXT);CREATE TABLE IF NOT EXISTS edge_days(n);');
  db.close();
  writeFileSync(file+'.checked.json',JSON.stringify({version:1,verified:true,source:'b'.repeat(64)}));
  let stale=0;
  const edge=new DatabaseSync(':memory:');
  t.after(()=>edge.close());
  const env={REPORTING_VPS:endpoint+'#'+keys.visitor,TOOL_REACH_KEY:'fixture-only',
    DB:new Proxy({},{get(){stale++;throw Error('Old database');}}),OUTAGE:d1(edge),STORAGE_MODE:'vps'};
  const handle=receiver(store,keys);
  let outage=false;
  t.mock.method(globalThis,'fetch',async (to,init)=>{
    assert.equal(to,endpoint);
    if(outage)throw Error('offline');
    return Response.json(await handle(new Headers(init.headers),init.body));
  });
  const jobs=[];
  const send=async(path,opts={},context=env)=>{
    const request=new Request('https://api.coolcode.ca'+path,opts);
    request.cf={colo:'YVR',country:'CA',asn:64500};
    const res=await worker.fetch(request,context,{waitUntil:promise=>jobs.push(promise)});
    await Promise.all(jobs.splice(0));
    return res.status;
  };
  assert.equal(await send('/health'),200);
  assert.equal(await send('/missing'),404);
  assert.equal(store.operations.prepare('SELECT sum(views) n FROM unusual_days').get().n,1);
  assert.equal(await send('/health',{}, {...env,OUTAGE:undefined}),503);
  assert.equal(await send('/report',{method:'POST'},{...env,STORAGE_MODE:'paused'}),503);
  assert.equal(await send('/event',{method:'OPTIONS',headers:{origin}},{...env,STORAGE_MODE:'paused'}),204);
  const id=randomUUID();
  const opts={method:'POST',headers:{origin,'Content-Type':'text/plain;cc='+id,'CF-Connecting-IP':'192.0.2.10'},
    body:JSON.stringify({type:'pageview',nav:'navigate',tool:'atip'})};
  outage=true;
  assert.equal(await send('/event-backup',opts),202);
  assert.deepEqual(edge.prepare("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name").all().map(r=>r.name),
    ['vps_event_outbox','vps_outage_days']);
  outage=false;
  assert.equal(await drainVps(env,true),true);
  assert.equal(edge.prepare('SELECT count(*) n FROM vps_event_outbox').get().n,0);
  await store.pump();
  assert.equal(store.total(),1);
  assert.equal(stale,0);
});
