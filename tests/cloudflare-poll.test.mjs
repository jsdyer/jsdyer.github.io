import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFile} from 'node:fs/promises';

const source=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url));
const {default:worker}=await import('data:text/javascript;base64,'+source.toString('base64'));
const origin='https://coolcode.ca', poll='expand-1', ip='192.0.2.54';
const empty={prices:0,inspections:0,permits:0,waits:0,history:0,other:0};

function storage(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(`CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT);
    CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,
      PRIMARY KEY(bucket,kind,client))`);
  const DB={
    prepare(query) {
      return {args:[],bind(...args){this.args=args;return this;},
        exec(){return {results:sql.prepare(query).all(...this.args)};},
        async first(field){const row=this.exec().results[0];return field ? row?.[field] : row;}};
    },
    async batch(statements) {
      sql.exec('BEGIN');
      try {
        const results=statements.map(s=>s.exec());
        sql.exec('COMMIT');
        return results;
      } catch(error) {
        sql.exec('ROLLBACK');
        throw error;
      }
    }
  };
  return {sql,DB};
}

function send(env,{method='GET',query='',headers={},data}={}) {
  return worker.fetch(new Request('https://worker.example/poll'+query,{
    method,headers:{Origin:origin,'Content-Type':'application/json','CF-Connecting-IP':ip,...headers},
    body:JSON.stringify(data)
  }),env);
}
async function result(response) {
  assert.equal(response.status,200);
  assert.equal(response.headers.get('cache-control'),'no-store');
  return response.json();
}
const tally=async env=>{
  const {active:{poll,counts,...other}}=await send(env).then(result);
  assert.ok(!('choice' in other));
  return {poll,counts};
};
const vote=async(env,token,choice)=>{
  const response=await send(env,{method:'POST',data:{poll,token,choice}}).then(result);
  return {poll:response.poll,counts:response.counts,choice:response.choice};
};

test('shared counts are visible to everyone while only the edit key retrieves or changes its own ballot',async t=>{
  const env=storage(t), a=crypto.randomUUID(), b=crypto.randomUUID();
  assert.deepEqual(await tally(env),{poll,counts:empty});
  assert.deepEqual(await vote(env,a,'prices'),{poll,counts:{...empty,prices:1},choice:'prices'});
  await vote(env,a.toUpperCase(),'prices');
  await vote(env,b,'prices');
  assert.deepEqual(await tally(env),{poll,counts:{...empty,prices:2}});
  assert.deepEqual(await vote(env,a,'waits'),{poll,counts:{...empty,prices:1,waits:1},choice:'waits'});
  assert.equal((await vote(env,b)).choice,'prices');
  assert.equal((await vote(env,crypto.randomUUID())).choice,null);
  const rows=env.sql.prepare('SELECT * FROM community_ballots').all();
  assert.equal(rows.length,2);
  for (const row of rows) {
    assert.deepEqual(Object.keys(row),['poll','ballot','choice']);
    assert.match(row.ballot,/^[0-9a-f]{64}$/);
  }
  assert.ok(!JSON.stringify(env.sql.prepare('SELECT * FROM limits').all()).includes(ip));
  for (let i=0;i<2;i++) {
    assert.deepEqual(await vote(env,a,null),{poll,counts:{...empty,prices:1},choice:null});
  }
  assert.equal((await vote(env,a)).choice,null);
  await vote(env,b,null);
  assert.deepEqual(await tally(env),{poll,counts:empty});
  assert.equal(env.sql.prepare('SELECT COUNT(*) n FROM community_ballots').get().n,0);
});

test('parallel participants count once each and repeated simultaneous writes cannot inflate a ballot',async t=>{
  const env=storage(t), tokens=Array.from({length:6},()=>crypto.randomUUID());
  await Promise.all(tokens.flatMap(token=>['other','history','permits'].map(async choice=>{
    const response=await vote(env,token,choice);
    assert.equal(response.choice,choice);
    assert.ok(response.counts[choice]>=1);
  })));
  const {counts}=await tally(env);
  assert.equal(Object.values(counts).reduce((a,b)=>a+b),tokens.length);
});

test('write throttling does not prevent reads or manufacture an empty tally on failure',async t=>{
  const env=storage(t),token=crypto.randomUUID();
  t.mock.timers.enable({apis:['Date'],now:Date.parse('2026-12-06T08:00:00Z')});
  for (let i=0;i<24;i++) await vote(env,token,'inspections');
  assert.equal((await send(env,{method:'POST',data:{poll,token,choice:'other'}})).status,429);
  assert.equal((await tally(env)).counts.inspections,1);
  assert.equal((await vote(env,token)).choice,'inspections');
  t.mock.timers.tick(300000);
  assert.equal((await vote(env,token,null)).choice,null);
  assert.equal((await send({})).status,503);
});

test('poll requires the CoolCode origin, exact fields, valid key, known question and fixed choices',async t=>{
  const env=storage(t);
  const pre=await send({},{method:'OPTIONS'});
  assert.equal(pre.status,204);
  assert.equal(pre.headers.get('access-control-allow-origin'),origin);
  const data={poll,token:crypto.randomUUID(),choice:'prices'};
  for (const [request,status] of [
    [{headers:{Origin:''}},403],
    [{method:'POST',data,headers:{Origin:'https://elsewhere.ca'}},403],
    [{query:'?poll=other'},400],[{query:'?poll=expand-1&token=x'},400],
    [{method:'PUT'},405],[{method:'POST',data,query:'?token=x'},400],
    [{method:'POST',data,headers:{'Content-Type':'text/plain'}},415],
    [{method:'POST',data:{message:'x'.repeat(600)}},413],
    ...[{poll:'!'},{token:null},{token:'short'},{choice:'!'},{choice:[]},{choice:1},{email:'x'}]
      .map(overrides=>[{method:'POST',data:{...data,...overrides}},400])
  ]) {
    const response=await send(env,request);
    assert.equal(response.status,status);
    if (status===403) assert.equal(response.headers.get('access-control-allow-origin'),null);
  }
  assert.equal(env.sql.prepare("SELECT COUNT(*) n FROM sqlite_master WHERE name='community_ballots'").get().n,0);
});

function admin(env,data,auth='Bearer owner-test-token') {
  return worker.fetch(new Request('https://worker.example/admin/homepage',{
    method:data?'POST':'GET',headers:{Origin:origin,Authorization:auth,'Content-Type':'application/json'},
    body:JSON.stringify(data)
  }),env);
}
function asOwner(t,id=911357) {
  t.mock.method(globalThis,'fetch',async url=>{
    assert.equal(String(url),'https://api.github.com/user');
    return Response.json({id});
  });
}
const start={action:'start',previous:poll,title:'Next question?',options:['First','Second']};
const settings={announcement:'',links:[]};
const v2={opening:'shopfronts',shortcuts:['copies','oil'],tools:[]};
test('only the owner can see history or edit polls and settings',async t=>{
  const env=storage(t);
  asOwner(t,1234);
  for (const data of [undefined,start]) {
    assert.equal((await admin(env,data,'')).status,401);
    assert.equal((await admin(env,data)).status,403);
  }
  assert.equal(env.sql.prepare("SELECT COUNT(*) n FROM sqlite_master WHERE name='community_polls'").get().n,0);
});

test('starting and closing polls is atomic, preserves history, and rejects outdated or invalid ballots',async t=>{
  asOwner(t);
  const env=storage(t),token=crypto.randomUUID();
  const first=(await send(env).then(result)).active;
  assert.equal(first.title,'Which CoolCode tool should I expand next?');
  assert.deepEqual(first.manual,empty);
  assert.deepEqual(first.options.map(o=>o.id),Object.keys(empty));
  await vote(env,token,'prices');
  const racing=await Promise.all([admin(env,start),admin(env,start)]);
  assert.deepEqual(racing.map(r=>r.status).sort(),[200,409]);
  const {polls:[next,old]}=await result(racing.find(r=>r.ok));
  assert.equal(next.title,start.title);
  assert.equal(next.closed,null);
  assert.deepEqual(next.options,[{id:'option-1',label:'First'},{id:'option-2',label:'Second'}]);
  assert.equal(old.closed,next.created);
  assert.equal(old.counts.prices,1);
  assert.equal((await send(env,{method:'POST',data:{poll,token,choice:'waits'}})).status,409);
  assert.equal((await vote(env,token)).choice,'prices');
  assert.equal((await vote(env,token,null)).choice,null);
  const select=(id,choice)=>send(env,{method:'POST',data:{poll:id,token,choice}});
  assert.equal((await select(next.poll,'prices')).status,400);
  assert.equal((await select('unknown','option-1')).status,404);
  assert.equal((await result(await select(next.poll,'option-1'))).choice,'option-1');
  const close={action:'close',poll:next.poll};
  await result(await admin(env,close));
  assert.equal((await admin(env,close)).status,409);
  assert.deepEqual(await send(env).then(result),{active:null,settings,v2});
  // A fresh Worker isolate must never re-open the default poll.
  assert.equal((await send({DB:{...env.DB}}).then(result)).active,null);
  const {polls}=await admin(env,{...start,previous:null}).then(result);
  assert.equal(polls.length,3);
  assert.equal(polls[1].counts['option-1'],1);
  assert.equal(polls[2].counts.prices,0);
  assert.equal(polls[0].counts['option-1'],0);
});

test('manual totals are independent of online ballots and stale edits fail',async t=>{
  asOwner(t);
  const env=storage(t),token=crypto.randomUUID();
  await vote(env,token,'prices');
  const manual={...empty,other:3,prices:8};
  const edit={action:'manual',poll,previous:empty,manual};
  const {polls:[updated]}=await admin(env,edit).then(result);
  assert.deepEqual(updated.manual,manual);
  assert.equal(updated.counts.prices,1);
  assert.deepEqual((await send(env).then(result)).active,updated);
  assert.equal((await admin(env,edit)).status,409);
  for (const invalid of [-1,1.5,1000001,null,'3']) {
    assert.equal((await admin(env,{...edit,previous:manual,manual:{...manual,prices:invalid}})).status,400);
  }
  assert.equal((await admin(env,{...edit,previous:manual,manual:{prices:2,other:3}})).status,400);
  await admin(env,{action:'close',poll}).then(result);
  const cleared=await admin(env,{...edit,previous:manual,manual:empty}).then(result);
  assert.deepEqual(cleared.polls[0].manual,empty);
  assert.equal(cleared.polls[0].counts.prices,1);
});

test('homepage links and questions are validated, and stale settings never overwrite newer edits',async t=>{
  asOwner(t);
  const env=storage(t);
  for (const invalid of [{title:' '},{title:'a'.repeat(141)},{options:['One']},{options:['A',' a ']},
      {options:['a','b'.repeat(91)]},{options:Array.from({length:9},(_,i)=>String(i))}]) {
    assert.equal((await admin(env,{...start,...invalid})).status,400);
  }
  const update=next=>admin(env,{action:'settings',previous:settings,settings:next});
  for (const url of ['//evil.example','/\\evil.example','javascript:alert(1)','https://coolcode.ca@evil.example',
      'https://evil.example','http://coolcode.ca','https://coolcode.ca.evil.example','/\n/evil.example']) {
    assert.equal((await update({announcement:'',links:[{title:'Example',url}]})).status,400,url);
  }
  assert.equal((await update({announcement:'a'.repeat(401),links:[]})).status,400);
  const links=['/about/','https://coolcode.ca/v2/#poll','https://funapps.ca/'].map(url=>({title:'Go',url}));
  assert.equal((await update({announcement:'',links:[...links,links[0]]})).status,400);
  const next={announcement:'New tools\nTry these',links};
  assert.deepEqual((await result(await update(next))).settings,next);
  assert.equal((await update(settings)).status,409);
  assert.deepEqual((await send(env).then(result)).settings,next);
  const cleared=await admin(env,{action:'settings',previous:next,settings}).then(result);
  assert.deepEqual(cleared.settings,settings);
});

test('V2 edits preserve shared settings, votes and ordered selections across upgrades',async t=>{
  asOwner(t);
  const env=storage(t);
  await vote(env,crypto.randomUUID(),'prices');
  const notice={announcement:'Shared news',links:[]};
  await admin(env,{action:'settings',settings:notice,previous:settings}).then(result);
  // Model the original deployment with only the notice row.
  env.sql.exec('DELETE FROM community_homepage WHERE id=2');
  const upgraded={DB:{...env.DB}};
  assert.deepEqual((await admin(upgraded).then(result)).v2,v2);
  const next={tools:['priceatlas','langleychanges'],opening:'orbit',shortcuts:['oil','maps','copies','lakes']};
  const edit={action:'v2',previous:v2,v2:next};
  assert.equal((await admin(upgraded,edit,'')).status,401);
  assert.deepEqual((await admin(upgraded,edit).then(result)).v2,next);
  assert.equal((await admin(upgraded,edit)).status,409);
  const page=await send(upgraded).then(result);
  assert.deepEqual(page.v2,next);
  assert.deepEqual(page.settings,notice);
  assert.equal(page.active.counts.prices,1);
  const clear={...v2,shortcuts:[]};
  assert.deepEqual((await admin(upgraded,{...edit,previous:next,v2:clear}).then(result)).v2,clear);
  assert.deepEqual((await send(upgraded).then(result)).v2,clear);
});

test('V2 accepts safe slugs, up to four distinct IDs per list and registered tools only',async t=>{
  asOwner(t);
  const env=storage(t);
  const edit={action:'v2',previous:v2,v2};
  for (const invalid of [{opening:''},{opening:null},{opening:'../orbit'},{opening:'https://evil.example'},
      {opening:'a'.repeat(65)},{shortcuts:'oil'},{shortcuts:['maps','maps']},{shortcuts:['maps#frag']},
      {shortcuts:['a','b','c','d','e']},{tools:null},{tools:['site']},{tools:['unknown-example']},
      {tools:['priceatlas','priceatlas']},{tools:['priceatlas','langleychanges','waitatlas','namewaves','planehere']},
      {announcement:'Unexpected'}]) {
    assert.equal((await admin(env,{...edit,v2:{...v2,...invalid}})).status,400);
  }
  assert.equal((await admin(env,{...edit,previous:{}})).status,400);
  assert.equal((await admin(env,{...edit,settings})).status,400);
  assert.deepEqual((await send(env).then(result)).v2,v2);
});
