import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFile} from 'node:fs/promises';

const src=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker,recordOutcome,outcomeReport,monitoredRoutes}=await import(
  'data:text/javascript;base64,'+Buffer.from(src+'\nexport {recordOutcome,outcomeReport,monitoredRoutes};').toString('base64'));
const route='/api/inspectiontrail/search';
const url=path=>new URL(path,'https://worker.example');
const origin='https://coolcode.ca';
function storage(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  const db={
    prepare(query) {
      return {args:[],bind(...args){this.args=args;return this;},
        exec(){return {results:sql.prepare(query).all(...this.args)}},
        async run(){return this.exec()},
        async first(column){const row=this.exec().results[0];return (column?row?.[column]:row) ?? null}};
    },
    async batch(statements){return statements.map(s=>s.exec());}
  };
  return {db,sql};
}

test('the route list covers public tool handlers without accepting arbitrary paths',()=>{
  const paths=new Set([...src.split('// Keep this list explicit.')[0].matchAll(/['"\x60](\/api\/[a-z-]+\/[a-z-]+)['"\x60]/g)].map(m=>m[1]));
  assert.deepEqual(monitoredRoutes,paths);
});

test('aggregate by UTC window, group shared limits, prune old dates and never store supplied text',async t=>{
  const {db,sql}=storage(t);
  const now=new Date('2026-12-04T13:11:59Z');
  const log=(date,status=502,reason='inspection_source_changed',path=route)=>recordOutcome(db,path,status,reason,new Date(date));
  await log('2026-11-04');
  await log('2026-11-05',504,'source_timeout');
  await log('2026-12-03T23:59:59Z');
  await log(now);
  await log('2026-12-04T10:00Z');
  await log('2026-12-04T13:12Z',200);
  await log('2026-12-04T13:13Z',429,'quota_wait');
  await log(now,502,'private query');
  await log(now,429,'client_wait');
  await log(now,429,'refresh_in_progress','/api/planehere/nearby');
  await log('2026-12-04T13:12Z',200,'ok','/api/planehere/nearby');
  await log(now,403,'origin_denied');
  await log(now,404,'inspection_not_found');
  await log(now,502,'source','/api/inspectiontrail/private');
  await log(now,403,'loc_http_403','/api/newspapers/search');
  const stored=sql.prepare('SELECT * FROM api_outcomes').all();
  assert.doesNotMatch(JSON.stringify(stored),/private|client_wait|origin_denied|inspection_not_found|2026-11-04/);
  const report=days=>outcomeReport(db,url('/admin/errors?days='+days),new Date('2026-12-04T14:00Z'));
  const {body}=await report(7);
  assert.equal(body.truncated,false);
  assert.equal(body.rows.length,5);
  assert.deepEqual({...body.rows.find(r=>r.code==='refresh_in_progress')},{
    route:'/api/planehere/nearby',status:429,code:'refresh_in_progress',count:1,
    first_at:'2026-12-04T13:11:00.000Z',last_at:'2026-12-04T13:11:00.000Z',
    last_ok_at:'2026-12-04T13:12:00.000Z'
  });
  assert.equal(body.rows[0].code,'quota_wait');
  assert.deepEqual({...body.rows.find(r=>r.code==='inspection_source_changed')},{
    route,status:502,code:'inspection_source_changed',count:3,first_at:'2026-12-03T23:59:00.000Z',
    last_at:'2026-12-04T13:11:00.000Z',last_ok_at:'2026-12-04T13:12:00.000Z'
  });
  assert.equal(body.rows.find(r=>r.status===403).last_ok_at,null);
  assert.ok(body.rows.some(r=>r.code==='worker_failure'));
  assert.equal((await report(1)).body.rows.find(r=>r.code==='inspection_source_changed').count,2);
  assert.equal((await report(30)).body.rows.length,6);
  assert.equal((await report(31)).status,400);
});

test('owner-only report observes real Worker responses without retaining the query',async t=>{
  const {db,sql}=storage(t),pending=[];
  const ctx={waitUntil:p=>pending.push(p)};
  const call=(path,headers={})=>worker.fetch(new Request(url(path),{headers:{Origin:origin,...headers}}),{DB:db},ctx);
  const path='/admin/errors',auth={Authorization:'Bearer test-owner-only'};
  const original=globalThis.fetch;
  t.after(()=>{globalThis.fetch=original});
  assert.equal((await call(path)).status,401);
  assert.equal((await call(path,{...auth,Origin:'https://elsewhere.example'})).status,403);
  globalThis.fetch=async()=>Response.json({id:1});
  assert.equal((await call(path,auth)).status,403);
  globalThis.fetch=async()=>Response.json({id:911357});
  assert.deepEqual((await (await call(path,auth)).json()).rows,[]);
  const failed=await call('/api/podcastroute/search?q=private-example');
  assert.equal(failed.status,503);
  assert.equal((await call('/api/inspectiontrail/search?q=x')).status,400);
  await Promise.all(pending);
  const response=await call(path,auth);
  assert.equal(response.headers.get('Cache-Control'),'no-store');
  const summary=await response.json();
  assert.equal(summary.days,7);
  assert.equal(summary.rows.length,1);
  assert.equal(summary.rows[0].code,'not_configured');
  assert.equal(summary.rows[0].route,'/api/podcastroute/search');
  assert.doesNotMatch(JSON.stringify(sql.prepare('SELECT * FROM api_outcomes').all()),/private-example|owner-only/);
});

test('logging failure leaves the tool response intact and emits only a fixed warning',async t=>{
  const pending=[],messages=[];
  const warn=console.warn;
  t.after(()=>{console.warn=warn});
  console.warn=(...args)=>messages.push(args);
  const response=await worker.fetch(new Request(url('/api/podcastroute/search?q=private-example')),
    {DB:{prepare(){throw Error('private storage detail')}}},{waitUntil:p=>pending.push(p)});
  assert.equal(response.status,503);
  assert.equal((await response.json()).error.code,'not_configured');
  await Promise.all(pending);
  assert.deepEqual(messages,[['CoolCode API outcome storage unavailable']]);
});

test('Inspection Trail food returns a logged 502 on incomplete listings, then accepts shared IDs',async t=>{
  const {db,sql}=storage(t),pending=[];
  sql.exec('CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT); CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client))');
  const original=globalThis.fetch;
  t.after(()=>{globalThis.fetch=original});
  let complete=false;
  const listing=name=>'<tr class="ResultsTableRow1"><td><a href="Details.aspx?Id1=123">'+name+'</a></td><td class="ResultsTableAddress">Main Street</td></tr>';
  globalThis.fetch=async (target,options)=>{
    if(target==='https://api.github.com/user')return Response.json({id:911357});
    assert.equal(new URL(target).hostname,'novascotia.ca');
    if(options.method==='GET')return new Response('<input type="hidden" name="__VIEWSTATE" value="fixture"><input type="hidden" name="__EVENTVALIDATION" value="fixture">');
    assert.equal(new URLSearchParams(options.body).get('TxtEstablishmentName'),'food');
    return new Response('<span id="lblLastUploadDateTime">4 Dec 2026</span><span id="LblResultsCount">2</span>'+listing('Cafe')+(complete?listing('Other listing'):''));
  };
  const ctx={waitUntil:p=>pending.push(p)};
  async function call(path,headers={}) {
    const response=await worker.fetch(new Request(url(path),{headers:{Origin:origin,...headers}}),{DB:db},ctx);
    await Promise.all(pending.splice(0));
    return [response.status,await response.json()];
  }
  const path=route+'?q=food&mode=search';
  const report=async()=> (await call('/admin/errors?days=7',{Authorization:'Bearer fixture-owner'}))[1].rows;
  assert.deepEqual(await report(),[]);
  const [status,body]=await call(path);
  assert.equal(status,502);
  assert.equal(body.error.code,'inspection_source_changed');
  assert.match(body.error.message,/provincial search could not be read/);
  const [incident]=await report();
  assert.equal(incident.route,route);
  assert.equal(incident.status,502);
  assert.equal(incident.code,body.error.code);
  assert.equal(incident.count,1);
  assert.equal(incident.last_ok_at,null);
  complete=true;
  const [ok,answer]=await call(path);
  assert.equal(ok,200);
  assert.equal(answer.data.total,2);
  assert.ok(answer.data.establishments.every(row=>row.shared_report));
  const [after]=await report();
  assert.equal(after.count,1);
  assert.ok(after.last_ok_at>=incident.last_at);
  assert.doesNotMatch(JSON.stringify(sql.prepare('SELECT * FROM api_outcomes').all()),/food|Cafe/);
});

test('only the owner can run a retained production drill and tests survive the traffic window',async t=>{
  const {db,sql}=storage(t);
  const original=globalThis.fetch;
  t.after(()=>{globalThis.fetch=original});
  let calls=0;
  globalThis.fetch=async target=>{
    assert.equal(target,'https://api.github.com/user');
    calls++;
    return Response.json({id:911357});
  };
  const call=(method,auth=true)=>worker.fetch(new Request(url('/admin/errors'),{
    method,headers:{Origin:origin,...(auth?{Authorization:'Bearer fixture-owner'}:{})}
  }),{DB:db},{});
  assert.equal((await call('POST',false)).status,401);
  for(let i=0;i<2;i++) {
    const response=await call('POST');
    assert.equal(response.status,200);
    assert.deepEqual(await response.json(),{recorded:true,status:502,code:'inspection_source_changed'});
  }
  const report=await (await call('GET')).json();
  assert.equal(calls,3);
  assert.deepEqual(report.rows,[]);
  assert.equal(report.tests.length,2);
  assert.ok(report.tests.every(row=>row.origin==='worker' && row.status===502 && row.route===route));
  const future=await outcomeReport(db,url('/admin/errors?days=1'),new Date('2099-01-01T00:00Z'));
  assert.deepEqual(JSON.parse(JSON.stringify(future.body.tests)),report.tests);
  assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM api_outcomes').get().n,0);
});

test('measured successes, durations and sample counts exclude older markers and expire together',async t=>{
  const {db,sql}=storage(t);
  const at=new Date('2026-12-10T10:01:15Z');
  const log=(status,sample,ms)=>recordOutcome(db,route,status,'source_timeout',at,null,sample,ms);
  await log(200,false,100);
  await log(204,false,400);
  await log(504,true,2000);
  await log(400,false,90);
  await recordOutcome(db,route,502,'inspection_source_changed',at,'fixture');
  sql.exec("UPDATE api_outcomes SET hits=17 WHERE status=504");
  const data=(await outcomeReport(db,url('/admin/errors?days=7'),at)).body;
  assert.equal(data.rows[0].count,17);
  assert.equal(data.tests.length,1);
  assert.deepEqual(data.daily.map(x=>[x.hits,x.status,x.sample,x.elapsed_ms,x.first_at]),[
    [2,200,0,500,'2026-12-10T10:01:00.000Z'],[1,504,1,2000,'2026-12-10T10:01:00.000Z']]);
  await outcomeReport(db,url('/admin/errors?days=30'),new Date('2027-01-09T12:00:00Z'));
  assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM api_lookup_daily').get().n,0);
});

test('the public sample hint only selects an aggregate bucket',async t=>{
  const {db,sql}=storage(t),pending=[];
  for(const marker of ['service-check','private-name']){
    const res=await worker.fetch(new Request(url('/api/podcastroute/search?q=private-example'),{
      headers:{Origin:origin,'X-CoolCode-Sample':marker}}),{DB:db},{waitUntil:p=>pending.push(p)});
    assert.equal(res.status,503);
  }
  await Promise.all(pending);
  const rows=sql.prepare('SELECT * FROM api_lookup_daily ORDER BY sample').all();
  assert.deepEqual(rows.map(x=>x.sample),[0,1]);
  assert.doesNotMatch(JSON.stringify(rows),/private-example|private-name/);
});

test('recording failures have independent windows and heartbeat without changing lookup totals',async t=>{
  const {db,sql}=storage(t),now=new Date('2026-12-27T00:15:00Z');
  const read=async days=>(await outcomeReport(db,url('/admin/errors?days='+days),now)).body;
  assert.equal((await read(1)).archive_at,null);
  sql.exec(`INSERT INTO recording_health VALUES('2026-12-26','Tool reach',3,'2026-12-26T23:46:00.000Z'),
    ('2026-12-26','Archive heartbeat',0,'2026-12-26T23:45:00.000Z')`);
  assert.deepEqual((await read(1)).recording,[]);
  assert.equal((await read(1)).archive_at,'2026-12-26T23:45:00.000Z');
  const weekly=await read(7);
  assert.equal(weekly.recording.length,1);
  assert.equal(weekly.recording[0].failures,3);
  assert.deepEqual(weekly.rows,[]);
  assert.deepEqual(weekly.daily,[]);
});

test('VPS archive heartbeat supersedes frozen D1 without hiding local lookup failures during outages',async t=>{
  const {db,sql}=storage(t),vps=storage(t),now=new Date('2027-01-02T12:00:00Z');
  const read=async archive=>(await outcomeReport(db,url('/admin/errors'),now,archive)).body;
  await read(db);
  sql.exec("INSERT INTO recording_health VALUES('2027-01-01','Archive heartbeat',0,'2027-01-01T09:00:00.000Z'),('2027-01-02','Lookup logging',3,'2027-01-02T11:30:00.000Z')");
  const offline=await read(vps.db);
  assert.equal(offline.archive_at,null);
  assert.equal(offline.archive_unavailable,true);
  assert.equal(offline.recording[0].failures,3);
  vps.sql.exec("CREATE TABLE recording_health(day TEXT,stage TEXT,failures INTEGER,last_at TEXT); INSERT INTO recording_health VALUES('2027-01-02','Archive heartbeat',0,'2027-01-02T11:52:00.000Z')");
  const fresh=await read(vps.db);
  assert.equal(fresh.archive_source,'vps');
  assert.equal(fresh.archive_at,'2027-01-02T11:52:00.000Z');
  assert.equal(fresh.archive_unavailable,false);
  assert.equal((await read(db)).archive_at,'2027-01-01T09:00:00.000Z');
});
