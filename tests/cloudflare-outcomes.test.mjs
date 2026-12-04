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
        exec(){return {results:sql.prepare(query).all(...this.args)}}};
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
  await log(now,429,'refresh_in_progress');
  await log(now,403,'origin_denied');
  await log(now,404,'inspection_not_found');
  await log(now,502,'source','/api/inspectiontrail/private');
  await log(now,403,'loc_http_403','/api/newspapers/search');
  const stored=sql.prepare('SELECT * FROM api_outcomes').all();
  assert.doesNotMatch(JSON.stringify(stored),/private|client_wait|refresh_in_progress|origin_denied|inspection_not_found|2026-11-04/);
  const report=days=>outcomeReport(db,url('/admin/errors?days='+days),new Date('2026-12-04T14:00Z'));
  const {body}=await report(7);
  assert.equal(body.truncated,false);
  assert.equal(body.rows.length,4);
  assert.equal(body.rows[0].code,'quota_wait');
  assert.deepEqual({...body.rows.find(r=>r.code==='inspection_source_changed')},{
    route,status:502,code:'inspection_source_changed',count:3,first_at:'2026-12-03T23:59:00.000Z',
    last_at:'2026-12-04T13:11:00.000Z',last_ok_at:'2026-12-04T13:12:00.000Z'
  });
  assert.equal(body.rows.find(r=>r.status===403).last_ok_at,null);
  assert.ok(body.rows.some(r=>r.code==='worker_failure'));
  assert.equal((await report(1)).body.rows.find(r=>r.code==='inspection_source_changed').count,2);
  assert.equal((await report(30)).body.rows.length,5);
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
