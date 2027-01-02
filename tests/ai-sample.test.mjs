import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {aiSampleDay,aiSampleQuery,archiveAiSample,archiveSharing,collectAiSample}
  from '../services/cloudflare-edge/sharing.mjs';
import {FIRST,DAY,iso,dayOf} from '../services/cloudflare-edge/history.mjs';

const begin=Date.parse('2026-12-25');
const path='/processinghistory/records/lb/';
function fixture(){
  const db=new DatabaseSync(':memory:');
  db.exec(readFileSync('services/cloudflare-edge/schema.sql','utf8'));
  // Exercise the actual SELECT, including the bot and navigation predicates.
  db.exec(`ATTACH DATABASE ':memory:' AS events;
    CREATE TABLE events.rumPageloadEvents(timestamp,requestHost,requestPath,refererHost,
      refererPath DEFAULT '/',refererScheme DEFAULT 'https',clientCountryCode,bot,navigationType)`);
  db.function('toDate',s=>s.slice(0,10));
  const insert=db.prepare(`INSERT INTO events.rumPageloadEvents
    (timestamp,requestHost,requestPath,refererHost,clientCountryCode,bot,navigationType) VALUES(?,?,?,?,?,?,?)`);
  const hits=(host,{day=0,country='LB',route=path,bot=0,nav='navigate',site='coolcode.ca'}={})=>
    insert.run(iso(begin+(day+.5)*DAY),site,route,host,country,bot,nav);
  const env={
    ANALYTICS_SQL:{query:({query,params})=>({data:db.prepare(query).all(params)})},
    ARCHIVE:{prepare(sql){const stmt=db.prepare(sql);return {bind:(...args)=>({
      run:()=>stmt.run(...args),all:()=>({results:stmt.all(...args)})})};},
      batch:writes=>writes.map(w=>w.run())}
  };
  const state=new Map(), storage={get:k=>state.get(k),put:(k,v)=>state.set(k,v)};
  const snapshots=()=>db.prepare('SELECT * FROM edge_ai_sample_days ORDER BY day').all()
    .map(({day,until_ms,summary})=>({day,until_ms,...JSON.parse(summary)}));
  return {env,hits,snapshots,storage,db};
}

test('eight direct assistant groups retain paired public destinations without conversation paths',async()=>{
  const {env,hits,snapshots}=fixture();
  assert.doesNotMatch(aiSampleQuery,/refererPath|requestQuery|userAgent|[Ii][Pp]Address/);
  for(const host of ['chatgpt.com','chat.openai.com','claude.ai','www.perplexity.ai',
    'gemini.google.com','copilot.microsoft.com','grok.com','chat.deepseek.com','chat.mistral.ai'])hits(host);
  hits('chatgpt.com',{country:'ua',route:'/processinghistory/records/ua/?private#hidden'});
  hits('claude.ai',{country:'T1',route:'/unlisted/private'});
  for(const host of ['fakechatgpt.com','chatgpt.com.example.org','openai.com','google.com',
    'www.google.com','microsoft.com','mistral.ai','deepseek.com',''])hits(host);
  for(const opts of [{bot:1},{nav:'reload'},{nav:'back_forward'},{site:'api.coolcode.ca'},
    {route:'/admin/'},{route:'/noticeguide/'},{route:'/pwncheck-kanon/'}])hits('chatgpt.com',opts);
  await collectAiSample(env,Date.parse(FIRST),begin+DAY);
  const [{rows}]=snapshots();
  assert.deepEqual(rows.filter(r=>r.country==='LB').map(r=>r.service).sort(),
    ['chatgpt','claude','copilot','deepseek','gemini','grok','mistral','perplexity']);
  assert.equal(rows.length,10);
  assert.deepEqual(rows[0],{service:'chatgpt',path,country:'LB',views:2});
  assert.deepEqual(rows.find(r=>r.country==='UA'),{service:'chatgpt',path:'/processinghistory/records/ua/',country:'UA',views:1});
  assert.deepEqual(rows.find(r=>r.country==='XX'),{service:'claude',path:'',country:'XX',views:1});
  assert.equal(rows.reduce((n,r)=>n+r.views,0),11);
  assert.doesNotMatch(JSON.stringify(rows),/private|hidden|unlisted|chatgpt\.com/);
});

test('AI sample backfills independently, keeps zeros distinct from gaps, protects prior snapshots and thresholds',async()=>{
  const {env,hits,snapshots,storage,db}=fixture();
  const now=begin+3.75*DAY;
  hits('chatgpt.com');
  hits('',{day:1});
  hits('claude.ai',{day:3});
  await archiveSharing(env,storage,now);
  await archiveAiSample(env,storage,now);
  const rows=snapshots();
  assert.deepEqual(rows.map(r=>r.day),['2026-12-25','2026-12-26','2026-12-28']);
  assert.equal(rows[0].from,FIRST);
  assert.equal(rows[0].rows.length,1);
  assert.deepEqual(rows[1].rows,[]);
  assert.equal(rows.at(-1).until_ms,now-600000);
  const ordinary=JSON.parse(db.prepare('SELECT summary FROM edge_sharing_days ORDER BY day LIMIT 1').get().summary);
  assert.equal(ordinary.other,1);
  assert.deepEqual(ordinary.rows,[]);
  hits('chatgpt.com',{day:2});
  await archiveAiSample(env,storage,now+60000);
  await collectAiSample(env,begin+3*DAY,now-1200000);
  assert.deepEqual(snapshots(),rows);
  const capped={...env,ANALYTICS_SQL:{query:q=>q.query===aiSampleQuery?{data:Array(5000)}:env.ANALYTICS_SQL.query(q)}};
  await assert.rejects(archiveAiSample(capped,storage,now+1800000),/Incomplete/);
  assert.deepEqual(snapshots(),rows);
  await archiveSharing(env,storage,now+1800000);
  assert.equal(db.prepare('SELECT count(*) n FROM edge_sharing_days').get().n,4);
  await archiveAiSample(env,storage,now+2100000);
  assert.equal(snapshots().length,4);
  const group={day:dayOf(begin),requestPath:path,refererHost:'chatgpt.com',clientCountryCode:'LB',n:'12'};
  const pack=groups=>JSON.parse(aiSampleDay(group.day,Date.parse(FIRST),begin+DAY,groups)).rows;
  assert.equal(pack([group,group])[0].views,24);
  assert.throws(()=>pack([{...group,n:-1}]));
  assert.throws(()=>pack([{...group,clientCountryCode:undefined}]));
});

test('assistant page titles never enter ordinary source URLs',async()=>{
  const {classifyReferrer}=await import('../services/cloudflare-edge/sharing-paths.mjs');
  for(const host of ['chatgpt.com','chat.openai.com','claude.ai','perplexity.ai','gemini.google.com',
      'copilot.microsoft.com','grok.com','chat.deepseek.com','chat.mistral.ai']){
    assert.equal(classifyReferrer(host,'https','/why-is-the-sky-blue/').url,'');
  }
});
