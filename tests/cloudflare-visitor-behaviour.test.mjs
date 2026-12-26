import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';

const script=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url));
const {default:visitor}=await import('data:text/javascript;base64,'+script.toString('base64'));
const origin='https://coolcode.ca',base='https://collector.test/admin/';
const headers={Origin:origin,Authorization:'Bearer ephemeral-owner'};
const range='?start=2026-12-25&end=2026-12-26';
const latest={
  day:'2026-12-26',from:'2026-12-26T00:00:00.000Z',through:'2026-12-26T00:15:00.000Z',
  captured:'2026-12-26T00:23:00.000Z',partial:false,closed:false,sampled:true,previous:true,
  bots:[{family:'Googlebot',requests:4,bytes:750,redirects:1,success:3,status:{200:3,301:1},
    formats:{html:2,xml:1},feeds:{latest:{checks:1,median:null,bins:[1,...Array(23).fill(0)]}},
    directories:{flightweather:{listed:0,unlisted:1,distinct:1,hits:1,repeats:0,returning:0,medianReturn:null,gap:false}}}],
  races:[{family:'Googlebot',tool:'sample',since:'2026-12-26T00:02:00.000Z',minutes:3}]
};

function setup(t,now='2026-12-26T00:25:00.000Z') {
  t.mock.method(Date,'now',()=>Date.parse(now));
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    assert.equal(url,'https://api.github.com/user');
    return Response.json({id:init.headers.Authorization===headers.Authorization?911357:42});
  });
  const db=new DatabaseSync(':memory:'),sql=[];
  t.after(()=>db.close());
  db.exec('CREATE TABLE edge_behaviour_private(day TEXT PRIMARY KEY,summary TEXT NOT NULL)');
  const DB={prepare(query){
    sql.push(query);
    const stmt=db.prepare(query);
    let args=[];
    return {bind(...params){args=params;return this;},async first(){return stmt.get(...args);},
      async all(){return {results:stmt.all(...args)};},async run(){return stmt.run(...args);}};
  },batch:statements=>Promise.all(statements.map(s=>s.run()))};
  const read=(query=range,auth=headers,method='GET')=>
    visitor.fetch(new Request(base+'behaviour'+query,{headers:auth,method}),{DB});
  const save=(day,row)=>db.prepare('INSERT OR REPLACE INTO edge_behaviour_private VALUES(?,?)')
    .run(day,typeof row==='string'?row:JSON.stringify(row));
  return {DB,db,sql,read,save};
}

test('the owner gets today’s small counts immediately with either sign-in and no archive writes',async t=>{
  const {DB,sql,read,save}=setup(t);
  const yesterday={...latest,day:'2026-12-25',from:'2026-12-25T07:09:07Z',through:latest.from,
    partial:true,closed:true,previous:false,bots:[],races:[]};
  save(latest.day,latest);
  save(yesterday.day,yesterday);
  const reply=await read();
  assert.equal(reply.status,200);
  assert.equal(reply.headers.get('Cache-Control'),'no-store');
  assert.equal(reply.headers.get('Access-Control-Allow-Origin'),origin);
  assert.deepEqual(await reply.json(),{version:1,days:[yesterday,latest]});
  assert.deepEqual(sql,['SELECT day,summary FROM edge_behaviour_private WHERE day BETWEEN ? AND ? ORDER BY day']);
  const res=await visitor.fetch(new Request(base+'session',{method:'POST',headers:{...headers,'X-CoolCode-Session':'1'}}),{DB});
  const Cookie=res.headers.get('Set-Cookie').split(';')[0];
  const saved=await read('?start=2026-12-26&end=2026-12-26',{Origin:origin,Cookie,'X-CoolCode-Session':'1'});
  assert.equal(saved.headers.get('Access-Control-Allow-Credentials'),'true');
  assert.deepEqual(await saved.json(),{version:1,days:[latest]});
});

test('unverified callers, foreign origins, preflights and unsupported methods never access the archive',async t=>{
  const {sql,read}=setup(t);
  for(const [auth,method,status] of [
    [{Origin:origin},'GET',401],[{Origin:origin,Authorization:'Bearer wrong-owner'},'GET',403],
    [{Origin:origin,'X-CoolCode-Session':'1'},'GET',401],[{...headers,Origin:'https://example.com'},'GET',403],
    [{Origin:origin},'OPTIONS',204],[headers,'POST',405]
  ])assert.equal((await read(range,auth,method)).status,status);
  assert.deepEqual(sql,[]);
});

test('dates must be unique, real, inclusive, within 31 days and at or before UTC today',async t=>{
  const {read,sql}=setup(t,'2027-03-01T00:00:00.000Z');
  for(const query of ['',range+'&end=2026-12-26',range+'&packed=true','?end=2026-12-26',
    '?start=2026-12-24&end=2026-12-25','?start=2027-02-29&end=2027-03-01',
    '?start=2027-02-28&end=2027-02-27','?start=2027-02-28&end=2027-03-02',
    '?start=2027-01-29&end=2027-03-01'])assert.equal((await read(query)).status,400,query);
  assert.deepEqual(sql,[]);
  // Missing dates remain missing. There is no synthetic zero for an outage.
  assert.deepEqual(await (await read('?start=2027-01-30&end=2027-03-01')).json(),{version:1,days:[]});
});

test('corruption and missing tables fail closed without disclosing database contents',async t=>{
  const {read,save,db}=setup(t);
  async function unavailable(){
    const reply=await read();
    assert.equal(reply.status,503);
    assert.deepEqual(await reply.json(),{error:'Crawler summaries are unavailable.'});
  }
  for(const row of ['bad json',{...latest,day:'2026-12-25'},{...latest,version:2},
    {...latest,through:'2026-12-27T00:01:00.000Z'},{...latest,from:'2026-12-25T23:00:00.000Z'},
    {...latest,captured:null},{...latest,bots:{}},{...latest,packed:'private'},
    {...latest,bots:[{...latest.bots[0],requests:500}]},
    {...latest,bots:[{...latest.bots[0],private:'secret'}]},{...latest,races:[{...latest.races[0],tool:'/private'}]}]){
    save(latest.day,row);
    await unavailable();
  }
  db.exec('DROP TABLE edge_behaviour_private');
  await unavailable();
});
