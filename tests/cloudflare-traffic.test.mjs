import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFile} from 'node:fs/promises';

const source=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker,stats,countEvent}=await import('data:text/javascript;base64,'+
  Buffer.from(source+'\nexport {stats,countEvent};').toString('base64'));
const origin='https://coolcode.ca';
const url=query=>new URL('/admin/stats'+query,origin);

function store(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(`CREATE TABLE counts(day TEXT,tool TEXT,experiment TEXT,variant TEXT,type TEXT,total INTEGER,
      PRIMARY KEY(day,tool,experiment,variant,type));
    CREATE TABLE reports(status TEXT);
    INSERT INTO reports VALUES('open'),('closed');`);
  const db={
    prepare(query) {
      return {args:[],bind(...args){this.args=args;return this;},
        exec(){return {results:sql.prepare(query).all(...this.args)}}};
    },
    async batch(statements){return statements.map(s=>s.exec());}
  };
  return {
    sql,db,
    add:(at,tool='site',type='pageview')=>countEvent(db,{tool,type,experiment:type==='pageview'?'':'trial',variant:type==='pageview'?'':'a'},new Date(at)),
    read:async (query,now='2026-12-04T10:37:49Z')=>(await stats(db,url(query),new Date(now))).body
  };
}

test('rolling counts include complete minutes, preserve daily counts and separate featured actions',async t=>{
  const {sql,add,read}=store(t);
  for(const time of ['02T10:36','02T10:37','03T10:36','03T10:37','04T10:36','04T10:37']){
    await add('2026-12-'+time+':53Z');
  }
  await add('2026-12-04T10:36:05Z');
  await add('2026-12-04T10:36:06Z','atip');
  await add('2026-12-04T10:36:06Z','atip','impression');
  await add('2026-12-04T10:36:06Z','atip','click');
  const day=await read('?hours=24');
  assert.equal(day.from,'2026-12-03T10:37:00.000Z');
  assert.equal(day.through,'2026-12-04T10:37:00.000Z');
  assert.equal(day.available_from,'2026-12-02T10:36:00.000Z');
  assert.equal(day.totalViews,4);
  assert.equal(day.openReports,1);
  assert.deepEqual(day.tools.map(row=>[row.tool,row.views]),[['site',3],['atip',1]]);
  assert.deepEqual(day.hourly.map(row=>[row.slot,row.views]),[[0,1],[23,3]]);
  assert.deepEqual({...day.cards[0]},{tool:'atip',experiment:'trial',variant:'a',impressions:1,clicks:1});
  assert.equal(day.experiments[0].clicks,1);
  assert.equal((await read('?hours=48')).totalViews,6);
  assert.equal((await read('?days=1')).totalViews,4);
  assert.equal((await read('')).totalViews,8);
  assert.equal((await read('?hours=48','2026-12-07T00:00:00Z')).totalViews,0);
  assert.equal(sql.prepare('SELECT COUNT(*) n FROM count_minutes').get().n,0);
  assert.equal((await read('?days=365','2026-12-07T00:00:00Z')).totalViews,8);
});

test('rolling windows never backfill historical totals or lose the first coverage minute',async t=>{
  const {sql,add,read}=store(t);
  sql.exec("INSERT INTO counts VALUES('2026-12-03','site','','','pageview',400)");
  const empty=await read('?hours=24');
  assert.equal(empty.available_from,null);
  assert.equal(empty.totalViews,0);
  await add('2026-12-04T09:45:32Z');
  await add('2026-12-04T09:43:00Z');
  const partial=await read('?hours=48');
  assert.equal(partial.available_from,'2026-12-04T09:43:00.000Z');
  assert.equal(partial.totalViews,2);
  const historical=await read('?months=3');
  assert.equal(historical.totalViews,402);
  assert.equal(historical.available_from,'2026-12-03');
  assert.equal(historical.from,'2026-09-05');
  assert.equal(historical.days,91);
  assert.equal((await read('?months=3','2024-05-30T19:00:00Z')).from,'2024-02-29');
  assert.equal((await read('?months=3','2026-12-31T23:00:00Z')).from,'2026-10-01');
  for(const days of [1,7,14,28,30,90,180,365])assert.equal((await read('?days='+days)).days,days);
});

test('traffic API checks owner and rejects ambiguous or unsupported periods',async t=>{
  const {db}=store(t);
  assert.equal((await worker.fetch(new Request(url('?hours=24')),{DB:db})).status,401);
  for(const query of ['?hours=25','?hours=24&days=7','?days=1&days=28','?months=1','?days=2']){
    assert.equal((await stats(db,url(query),new Date())).status,400);
  }
});
