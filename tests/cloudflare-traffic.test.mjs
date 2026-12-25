import {upgradeTraffic} from './traffic-schema.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFile} from 'node:fs/promises';

const source=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker,stats,countEvent,publishedPage}=await import('data:text/javascript;base64,'+
  Buffer.from(source+'\nexport {stats,countEvent,publishedPage};').toString('base64'));
const origin='https://coolcode.ca';
const url=query=>new URL('/admin/stats'+query,origin);

function store(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(`CREATE TABLE counts(day TEXT,tool TEXT,experiment TEXT,variant TEXT,type TEXT,total INTEGER,
      PRIMARY KEY(day,tool,experiment,variant,type));
    CREATE TABLE reports(status TEXT);
    INSERT INTO reports VALUES('open'),('closed');`);
  upgradeTraffic(sql);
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
  assert.deepEqual(day.lifetime,{first:'2026-12-02',last:'2026-12-04',views:8,
    site:7,tools:1,outside:null,requestedAt:'2026-12-04T10:37:49.000Z'});
  const today=await read('?days=1');
  assert.equal(today.lifetime.outside,4);
  assert.equal(today.totalViews+today.lifetime.outside,day.lifetime.views);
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
  sql.exec("INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES('2026-12-03','site','','','pageview',400)");
  const empty=await read('?hours=24');
  assert.equal(empty.available_from,null);
  assert.equal(empty.totalViews,0);
  assert.equal(empty.lifetime.views,400);
  assert.equal(empty.lifetime.first,'2026-12-03');
  await add('2026-12-04T09:45:32Z');
  await add('2026-12-04T09:43:00Z');
  const partial=await read('?hours=48');
  assert.equal(partial.available_from,'2026-12-04T09:43:00.000Z');
  assert.equal(partial.totalViews,2);
  const historical=await read('?months=3');
  assert.equal(historical.totalViews,402);
  assert.equal(historical.lifetime.views,402);
  assert.equal(historical.lifetime.tools+historical.lifetime.site,402);
  assert.equal(historical.available_from,'2026-12-03');
  assert.equal(historical.from,'2026-09-05');
  assert.equal(historical.days,91);
  assert.equal((await read('?months=3','2024-05-30T19:00:00Z')).from,'2024-02-29');
  assert.equal((await read('?months=3','2026-12-31T23:00:00Z')).from,'2026-10-01');
  for(const days of [1,7,14,28,30,90,180,365])assert.equal((await read('?days='+days)).days,days);
});

test('short and custom windows align finer slots with complete minutes and preserve hourly totals',async t=>{
  const {add,read}=store(t);
  for(const time of ['09:36','09:37','09:41','09:42','10:36','10:37']){
    await add('2026-12-04T'+time+':59Z');
  }
  const hour=await read('?hours=1');
  assert.equal(hour.from,'2026-12-04T09:37:00.000Z');
  assert.equal(hour.totalViews,4);
  assert.equal(hour.slotMinutes,5);
  assert.deepEqual(hour.intervals.map(row=>[row.slot,row.views]),[[0,2],[1,1],[11,1]]);
  assert.deepEqual(hour.hourly,[{slot:0,views:4}]);
  const two=await read('?hours=2');
  assert.equal(two.slotMinutes,5);
  assert.deepEqual(two.hourly,[{slot:0,views:1},{slot:1,views:4}]);
  for(const hours of [3,4,8,12]){
    const data=await read('?hours='+hours);
    assert.equal(data.slotMinutes,15);
    assert.equal(data.intervals.reduce((n,row)=>n+row.views,0),5);
  }
  assert.equal((await read('?hours=25')).hours,25);
  assert.equal((await read('?days=2')).totalViews,6);
});

test('traffic API checks owner and rejects ambiguous or unsupported periods',async t=>{
  const {db}=store(t);
  assert.equal((await worker.fetch(new Request(url('?hours=24')),{DB:db})).status,401);
  for(const query of ['?hours=49','?hours=0','?hours=-1','?hours=1.5','?hours=1e1','?hours=1&hours=2',
    '?hours=24&days=7','?days=1&days=28','?months=1','?days=366','?days=0','?days=2.5','?days=']){
    assert.equal((await stats(db,url(query),new Date())).status,400);
  }
});

test('individual pages partition site totals once in rolling and daily windows',async t=>{
  const {db,add,read}=store(t);
  const at='2026-12-04T10:35:00Z';
  await add(at); // Older browser without a page label.
  await add(at,'atip');
  for(const id of ['1111111111111111','2222222222222222','1111111111111111']){
    await countEvent(db,{tool:'site',type:'pageview',experiment:id,variant:''},new Date(at));
  }
  for(const period of ['?hours=1','?days=1']){
    const r=await read(period);
    assert.equal(r.totalViews,5);
    assert.equal(r.tools.find(x=>x.tool==='site').views,4);
    assert.deepEqual(r.sitePages.map(x=>[x.id,x.views]),[['1111111111111111',2],['2222222222222222',1]]);
    assert.equal(r.experiments.length,0);
    assert.equal(r.cards.length,0);
  }
});

test('only published codes survive, with a fixed public lookup and safe fallback',async()=>{
  let calls=0;
  const id='1234567890abcdef';
  const read=async(url,options)=>{
    assert.equal(url,'https://coolcode.ca/assets/site-page-ids.json');
    assert.equal(options.redirect,'manual');
    calls++;
    return Response.json([id]);
  };
  assert.equal(await publishedPage('/private/?q=term',1,read),'');
  assert.equal(calls,0);
  assert.equal(await publishedPage(id,2,read),id);
  assert.equal(await publishedPage('eeeeeeeeeeeeeeee',3,read),'');
  assert.equal(calls,1);
  const down=async()=>{throw Error('offline')};
  assert.equal(await publishedPage(id,400000,down),id);
  assert.equal(await publishedPage('eeeeeeeeeeeeeeee',400001,down),'');
});
