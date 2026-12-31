import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {DatabaseSync} from 'node:sqlite';
import {studyFamilies,ownerOnlyFamilies} from '../services/cloudflare-edge/patterns.mjs';

const load=path=>readFile(new URL('../services/'+path,import.meta.url),'utf8');
const source=await load('cloudflare-visitor/worker.js');
const collector=await load('cloudflare-edge/patterns.mjs');
const compile=async script=>(await import('data:text/javascript;base64,'+Buffer.from(script).toString('base64'))).default;
const worker=await compile(source);
const ids=JSON.parse(collector.match(/const reviewed=new Map\(Object.entries\((\{[^}]+\})\)\)/)[1]);
// Synthetic replays use separate checksums in a test-only Worker instance.
// No reviewed observations or saved credentials belong in these fixtures.
const fixtures=Object.keys(ids).map(id=>({id,day:id.slice(0,10),example:true}));
let fixtureSource=source;
for(const c of fixtures)fixtureSource=fixtureSource.replace(ids[c.id],createHash('sha256').update(JSON.stringify(c)).digest('hex'));
const example=await compile(fixtureSource);
const origin='https://coolcode.ca',base='https://collector.test/admin/';
const headers={Origin:origin,Authorization:'Bearer ephemeral-owner'};
const start='2026-12-25',end='2026-12-26',range='?start='+start+'&end='+end;
const zero=Date.parse(end),through=zero+3600000,captured=through+480000;
const mark={firstSeen:through-240000,lastSeen:through,active:true};
const today={day:end,through,captured,closed:false,sampled:true,partial:true,signals:[
  {...mark,kind:'rhythm',family:'Googlebot',other:null,tool:null,volume:11,metric:5},
  {...mark,kind:'boundary',family:'Applebot',other:null,tool:'lakeprofiles',volume:500,metric:80},
  {...mark,kind:'sitemap',family:'Googlebot',other:null,tool:'flightweather',volume:465,metric:90,
    lastSeen:mark.firstSeen,active:false},
  {...mark,kind:'split',family:'Applebot',other:'Bingbot',tool:'importtrail',volume:123,metric:60}
]};
const prior={day:start,through:zero,captured:zero+900000,closed:true,sampled:false,partial:false,signals:[]};

function setup(t) {
  t.mock.method(Date,'now',()=>Date.parse('2027-03-01T00:25:00Z'));
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    assert.equal(url,'https://api.github.com/user');
    return Response.json({id:init.headers.Authorization===headers.Authorization?911357:42});
  });
  const db=new DatabaseSync(':memory:'),sql=[];
  t.after(()=>db.close());
  db.exec('CREATE TABLE distributed_reviews(day TEXT PRIMARY KEY,evidence TEXT);'+
    'CREATE TABLE edge_pattern_private(day TEXT PRIMARY KEY,captured_ms INTEGER,summary TEXT);'+
    'CREATE TABLE edge_pattern_cases(id TEXT PRIMARY KEY,day TEXT,reviewed TEXT)');
  const DB={prepare(query){
    sql.push(query);
    const stmt=db.prepare(query);
    let args=[];
    return {bind(...params){args=params;return this;},async first(){return stmt.get(...args);},
      async all(){return {results:stmt.all(...args)};},async run(){return stmt.run(...args);}};
  },batch:statements=>Promise.all(statements.map(s=>s.run()))};
  const read=(query=range,auth=headers,method='GET',instance=worker)=>
    instance.fetch(new Request(base+'patterns'+query,{headers:auth,method}),{DB});
  const save=row=>db.prepare('INSERT OR REPLACE INTO edge_pattern_private VALUES(?,?,?)')
    .run(row.day,row.captured,JSON.stringify(row));
  const replay=c=>db.prepare('INSERT OR REPLACE INTO edge_pattern_cases VALUES(?,?,?)')
    .run(c.id,c.day,JSON.stringify(c));
  return {DB,db,sql,read,save,replay};
}

test('visitor and collector agree on every reviewed replay and crawler family',()=>{
  assert.deepEqual(JSON.parse(source.match(/const patternCases=new Map\(Object.entries\((\{[^}]+\})\)\)/)[1]),ids);
  const names=source.match(/const patternFamilies=new Set\((\[[^\]]+\])\)/)[1];
  assert.deepEqual(new Set(JSON.parse(names.replaceAll("'",'"'))),new Set([...studyFamilies,...ownerOnlyFamilies]));
});

test('automatic HTTP cards are available privately at the first checkpoint, with a strict schema',async t=>{
  const {read,save}=setup(t);
  const card={day:end,id:end+'-http-googlebot',family:'Googlebot',requests:2200,
    missing:1050,redirects:0,bins:null,top:null,peak:null,gap:null,
    sampled:true,partial:true,reasons:['missing']};
  save({...today,httpCases:[card]});
  assert.equal((await read(range,{Origin:origin})).status,401);
  assert.deepEqual((await (await read(range+'&cases=0')).json()).days[0].httpCases,[card]);
  for(const httpCases of [[card,card],[{...card,url:'private'}],[{...card,partial:false}],
      [{...card,day:start,id:start+'-http-googlebot'}],[{...card,redirects:9}]]) {
    save({...today,httpCases});
    assert.equal((await read()).status,503);
  }
});

test('private names can appear before public study review, including paired matches',async t=>{
  const {read,save}=setup(t);
  const signals=ownerOnlyFamilies.map(family=>({...today.signals[3],family}));
  signals.push({...today.signals[3],other:ownerOnlyFamilies[0]});
  save({...today,signals});
  assert.deepEqual((await (await read()).json()).days[0].signals,signals);
});

test('both sign-ins see current provisional and earlier matches behind no-store',async t=>{
  const {DB,sql,read,save,replay}=setup(t);
  t.mock.method(Date,'now',()=>captured);
  save(today);save(prior);
  fixtures.forEach(replay);
  const reply=await read(range,headers,'GET',example);
  assert.equal(reply.status,200);
  assert.equal(reply.headers.get('Cache-Control'),'no-store');
  assert.equal(reply.headers.get('Access-Control-Allow-Origin'),origin);
  assert.deepEqual(await reply.json(),{version:1,start,end,distributedCases:[],days:[prior,today],cases:fixtures});
  assert.equal(sql.length,3);
  assert.ok(sql.every(q=>q.startsWith('SELECT ')&&!/packed|edge_case_evidence|edge_behaviour_days/.test(q)));
  const res=await worker.fetch(new Request(base+'session',{method:'POST',headers:{...headers,'X-CoolCode-Session':'1'}}),{DB});
  const Cookie=res.headers.get('Set-Cookie').split(';')[0];
  const saved=await read('?start='+end+'&end='+end,{Origin:origin,Cookie,'X-CoolCode-Session':'1'},'GET',example);
  assert.equal(saved.headers.get('Access-Control-Allow-Credentials'),'true');
  assert.deepEqual(await saved.json(),{version:1,start:end,end,distributedCases:[],days:[today],cases:fixtures});
});

test('absent, changed and unapproved replays cannot leak data or block other matches',async t=>{
  const {db,read,save,replay}=setup(t);
  save(today);
  replay(fixtures[0]);
  replay({...fixtures[1],packed:'secret'});
  replay(fixtures[3]);
  replay({id:'unapproved',day:start,extra:'secret'});
  db.prepare('UPDATE edge_pattern_cases SET day=? WHERE id=?').run(start,fixtures[3].id);
  assert.deepEqual(await (await read(range,headers,'GET',example)).json(),
    {version:1,start,end,distributedCases:[],days:[today],cases:[fixtures[0]]});
  assert.deepEqual(await (await read()).json(),{version:1,start,end,distributedCases:[],days:[today],cases:[]});
});

test('auto-refresh skips the replay table and missing capture dates stay absent',async t=>{
  const {db,read,save,sql}=setup(t);
  save(today);
  db.exec('DROP TABLE edge_pattern_cases');
  assert.deepEqual(await (await read(range+'&cases=0')).json(),{version:1,start,end,distributedCases:[],days:[today],cases:[]});
  assert.equal(sql.length,2);
  assert.match(sql[1],/FROM distributed_reviews/);
  assert.match(sql[0],/FROM edge_pattern_private/);
});

test('unverified callers, foreign origins, preflights and unsupported methods do not read the archive',async t=>{
  const {sql,read}=setup(t);
  for(const [auth,method,status] of [
    [{Origin:origin},'GET',401],[{Origin:origin,Authorization:'Bearer wrong-owner'},'GET',403],
    [{Origin:origin,'X-CoolCode-Session':'1'},'GET',401],[{...headers,Origin:'https://example.com'},'GET',403],
    [{Origin:origin},'OPTIONS',204],[headers,'POST',405]
  ])assert.equal((await read(range,auth,method)).status,status);
  assert.deepEqual(sql,[]);
});

test('single start and end, at most 31 real UTC dates including today, optional cases=0 only',async t=>{
  const {read,sql}=setup(t);
  for(const query of ['',range+'&end='+end,range+'&packed=true',range+'&cases=1',range+'&cases=0&cases=0',
    '?end='+end,'?start=2026-12-24&end='+end,'?start=2027-02-29&end=2027-03-01',
    '?start=2027-02-28&end=2027-02-27','?start=2027-02-28&end=2027-03-02',
    '?start=2027-01-29&end=2027-03-01'])assert.equal((await read(query)).status,400,query);
  assert.deepEqual(sql,[]);
  assert.equal((await read('?start=2027-01-30&end=2027-03-01')).status,200);
});

test('invalid projections fail closed, with no raw details in errors',async t=>{
  const {read,save,db}=setup(t);
  async function unavailable(){
    const reply=await read();
    assert.equal(reply.status,503);
    assert.deepEqual(await reply.json(),{error:'Crawler patterns are unavailable.'});
  }
  const s=today.signals[0];
  for(const patch of [{private:'secret'},{through:zero},{closed:true},{through:captured+1},{sampled:null},
    {signals:{}},{signals:[s,s]},...[{metric:1},{volume:9},{active:false},{other:'Bingbot'},{family:'unknown'},
      {firstSeen:zero},{firstSeen:through+1},{lastSeen:through+1},{tool:'secret'},{kind:'private'},{extra:'secret'}]
      .map(p=>({signals:[{...s,...p}]}))]){
    save({...today,...patch});
    await unavailable();
  }
  save(today);
  db.exec('UPDATE edge_pattern_private SET captured_ms=captured_ms+1');
  await unavailable();
  db.exec("UPDATE edge_pattern_private SET summary='malformed secret'");
  await unavailable();
  db.exec('DROP TABLE edge_pattern_private');
  await unavailable();
});

test('accept seven match types and reject impossible rhythm observations',async t=>{
  const {read,save}=setup(t);
  const a={...mark,kind:'continuous',family:'meta-webindexer',tool:null,other:null,volume:993,metric:1000};
  const b={...a,kind:'pauses',family:'SERankingBacklinksBot',volume:45,metric:50};
  const c={...a,kind:'render',family:'Baiduspider',other:'Baiduspider-render',volume:40,metric:60};
  const signals=[...today.signals,a,b,c];
  save({...today,signals});
  assert.deepEqual((await (await read()).json()).days.at(-1).signals,signals);
  for(const s of [{...a,volume:989},{...a,metric:990},{...a,metric:1441,volume:1441},{...a,volume:710,metric:710},
    {...b,metric:51},{...b,volume:44},{...b,volume:120,metric:121},{...c,other:'Googlebot'},
    {...c,family:'SofyaBot'},{...c,metric:65},{...c,volume:39},{...b,tool:'planetpapers'}]){
    save({...today,signals:[s]});
    assert.equal((await read()).status,503);
  }
});

test('validate pause, batch, sitemap and redirect metrics on every private refresh',async t=>{
  const {read,save}=setup(t);
  const make=(kind,family,volume,metric)=>({...mark,kind,family,volume,metric,other:null,tool:null});
  const signals=[make('backoff','ClaudeBot',20,900),make('batches','MJ12bot',120,3),
    make('cutoff','AhrefsBot',40,2),make('redirect','Googlebot',50,80)];
  save({...today,signals});
  assert.deepEqual((await (await read(range+'&cases=0')).json()).days.at(-1).signals,signals);
  for(const [s,patch] of [[0,{metric:899}],[0,{metric:21601}],[0,{volume:19}],[1,{metric:2}],
    [1,{volume:119}],[2,{volume:39}],[2,{metric:1}],[3,{volume:49}],[3,{metric:81}],
    [3,{metric:110}],[3,{tool:'importtrail'}],[3,{other:'Googlebot'}],[0,{q:[]}]]) {
    save({...today,signals:[{...signals[s],...patch}]});
    assert.equal((await read()).status,503);
  }
});

test('accept only valid new watch matches on or after collection began',async t=>{
  const {read,save}=setup(t);
  const day='2026-12-28',through=Date.parse(day)+3600000,captured=through+480000;
  const make=(kind,family,tool,volume,metric)=>({kind,family,tool,other:null,volume,metric,active:true,
    firstSeen:through,lastSeen:through});
  const signals=[make('outside','SERankingBacklinksBot','flightweather',1440,50),
    make('focus','GPTBot','ix-ledger',1234,90),make('clock','SeltzSitemapFetcher',null,5,120),
    make('self','CoolCode checks',null,11450,50)];
  const query='?start='+day+'&end='+day+'&cases=0';
  save({...today,day,through,captured,signals});
  assert.deepEqual((await (await read(query)).json()).days[0].signals,signals);
  for(const [i,patch] of [[0,{volume:99}],[0,{volume:2881}],[0,{metric:60}],[0,{tool:'unknown'}],
    [1,{volume:999}],[1,{tool:'unsafe/path'}],[1,{metric:82}],[2,{volume:2}],[2,{metric:721}],
    [3,{volume:9999}],[3,{metric:30}],[3,{family:'Googlebot'}],[2,{family:'CoolCode checks'}]]) {
    save({...today,day,through,captured,signals:[{...signals[i],...patch}]});
    assert.equal((await read(query)).status,503);
  }
});
