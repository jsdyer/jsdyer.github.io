import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';
import {archiveSharing,collectSharing,sharingDay} from '../services/cloudflare-edge/sharing.mjs';
import {readSharingDays} from '../admin/sharing-model.mjs';
import {DAY,FIRST,iso,dayOf} from '../services/cloudflare-edge/history.mjs';

const schema=await readFile('services/cloudflare-edge/schema.sql','utf8');
const script=await readFile('services/cloudflare-visitor/worker.js');
const visitor=(await import('data:text/javascript;base64,'+script.toString('base64'))).default;
const first=Date.parse('2026-12-25');
const end=dayOf(first+8*DAY);
const landing='/postmarkplaces/archive/';
function data() {
  const sqlite=new DatabaseSync(':memory:');
  sqlite.exec(schema);
  return {sqlite,prepare(q){
    const st=sqlite.prepare(q);let args=[];
    return {bind(...a){args=a;return this;},all(){return {results:st.all(...args)};},
      first(){return st.get(...args);},run(){return st.run(...args);}};
  },batch(statements){return statements.map(s=>s.run());}};
}
function group(day,n,host='www.facebook.com',source='/',path=landing){
  return {day,n,refererHost:host,refererScheme:'https',refererPath:source,requestPath:path};
}
function fixture(db,overrides={}) {
  const groups=[
    group('2026-12-28',1,'github.com','/jsdyer/tuitiontrail','/tuitiontrail/'),
    group('2026-12-28',1,'github.com','/other/private-project'),
    group('2026-12-31',24),group('2026-12-31',6,'m.facebook.com'),
    group('2026-12-31',9,'facebook.com','/','/carecompass/'),group('2027-01-01',3),
    group('2027-01-02',1)
  ];
  const coverage=Array.from({length:9},(_,i)=>({day:dayOf(first+i*DAY),n:80}));
  return {ARCHIVE:db,ANALYTICS_SQL:{query({query,params:{start,end}}) {
    assert.doesNotMatch(query,/requestQuery|[Ii][Pp]Address|userAgent/);
    const rows=query.includes('refererHost')?groups:coverage;
    return {data:rows.filter(({day})=>Date.parse(day)<Date.parse(end)&&Date.parse(day)+DAY>Date.parse(start))};
  }},...overrides};
}

test('same-group public paths, site threshold and approved project links only',()=>{
  const day=end, rows=[group(day,1,'private.example.com','/news/secret/'),
    group(day,3,'www.facebook.com','/','/postmarkplaces/archive/#office=101'),
    group(day,1,'github.com','/jsdyer/tuitiontrail?abc=123','/tuitiontrail/'),
    group(day,1,'github.com','/jsdyer/unknown-repo'),
    group(day,4,'docs.example.net','/account/secret','/admin/'),
    group(day,4,'docs.example.net','/login/?code=secret','/anything?key=secret'),
    group(day,10,'coolcode.ca')];
  const s=sharingDay(day,Date.parse(day),Date.parse(day)+DAY,rows);
  assert.doesNotMatch(s,/secret|unknown-repo|office=|private|abc|account/);
  const data=JSON.parse(s);
  assert.equal(data.total,10);
  assert.equal(data.other,2);
  assert.deepEqual(data.rows.map(r=>r.status),['withheld','domain','path']);
  assert.equal(data.rows[1].path,landing);
  assert.equal(data.rows[2].url,'https://github.com/jsdyer/tuitiontrail');
  assert.throws(()=>sharingDay(day,first,first+DAY,[group(day,-1)]));
});

test('backfill first partial, real zeroes, replace late cuts and keep newer counts after failure',async()=>{
  const db=data(), state=new Map(), env=fixture(db);
  const storage={get:key=>state.get(key),put:(k,v)=>state.set(k,v)};
  const now=first+8.5*DAY;
  const load=()=>db.sqlite.prepare('SELECT * FROM edge_sharing_days ORDER BY day').all();
  await archiveSharing(env,storage,now);
  const before=load();
  assert.equal(before.length,9);
  assert.equal(JSON.parse(before[0].summary).from,FIRST);
  assert.equal(JSON.parse(before[0].summary).total,0);
  assert.equal(before.at(-1).until_ms,now-600000);
  assert.equal(JSON.parse(before[6].summary).total,39);
  await archiveSharing(env,storage,now+60000);
  await collectSharing(env,first+8*DAY,now-1200000);
  assert.deepEqual(before,load());
  db.sqlite.exec("DELETE FROM edge_sharing_days WHERE day IN ('2026-12-26','2026-12-29')");
  for(let i=1;i<=2;i++)await archiveSharing(env,storage,now+i*1800000);
  assert.equal(load().length,9);
  const good=load();
  const capped=fixture(db,{ANALYTICS_SQL:{query:({query})=>({data:query.includes('refererPath')?Array(5000):[{day:end,n:10}]})}});
  await assert.rejects(collectSharing(capped,first+8*DAY,now+7200000),/Incomplete/);
  assert.deepEqual(load(),good);
});

test('private range uses prior full days, flags a first jump once and separates record observations',async t=>{
  const DB=data();
  const owner={Authorization:'Bearer test-ephemeral',Origin:'https://coolcode.ca'};
  const get=(q,headers=owner)=>visitor.fetch(new Request('https://api.coolcode.ca/admin/sharing?'+q,{headers}),{DB});
  const query='start=2026-12-31&end='+end;
  t.mock.method(Date,'now',()=>first+8.5*DAY);
  assert.equal((await get(query,{})).status,401);
  t.mock.method(globalThis,'fetch',async()=>Response.json({id:911357}));
  for(const q of ['start=2026-12-32&end='+end,query+'&foo=1','start=2026-01-01&end='+end,query+'&end='+end]){
    assert.equal((await get(q)).status,400);
  }
  await collectSharing(fixture(DB),Date.parse(FIRST),first+8.5*DAY);
  DB.sqlite.exec("INSERT INTO sharing_records VALUES('2026-12-31','hidden','facebook.com',11370,3),('2026-12-31','masked',NULL,NULL,1)");
  const response=await get(query);
  assert.equal(response.status,200);
  assert.equal(response.headers.get('Cache-Control'),'no-store');
  const report=await response.json();
  const days=readSharingDays(report,'2026-12-31',end);
  assert.equal(days.length,3);
  assert.equal(days[0].total,39);
  assert.deepEqual(days[0].rows.map(r=>r.views),[30,9]);
  assert.deepEqual(days[0].signals.map(r=>r.kind),['new','spike']);
  assert.equal(days[0].signals[0].days,5);
  assert.deepEqual(days[0].records,[{domain:'facebook.com',path:landing+'#office=11370',views:3}]);
  assert.equal(days[1].signals.length,0);
  assert.doesNotMatch(JSON.stringify(report),/masked|hidden/);
  DB.sqlite.exec("DELETE FROM edge_sharing_days WHERE day='2026-12-30'");
  assert.deepEqual((await (await get(query)).json()).days[0].signals,[]);
  DB.sqlite.exec("DELETE FROM edge_sharing_days WHERE day='2026-12-31'");
  const pending=readSharingDays(await (await get(query)).json(),'2026-12-31',end)[0];
  assert.ok(pending.missing);
  assert.equal(pending.records.length,1);
});
