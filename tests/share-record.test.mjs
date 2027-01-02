import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';

const read=path=>readFileSync(new URL('../services/'+path,import.meta.url),'utf8');
const source=read('cloudflare-visitor/worker.js')+'\nexport {budgetSchema,exclusionSchema,exclusionTag};';
const {default:worker,budgetSchema,exclusionSchema,exclusionTag}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const record={domain:'facebook.com',office:11370};
const launch=Date.parse('2027-01-02T23:59:00Z');

function fixture(t){
  t.mock.timers.enable({apis:['Date'],now:launch});
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(read('cloudflare-edge/schema.sql'));
  sql.exec(budgetSchema+';'+exclusionSchema+';');
  sql.exec('CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT); CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client))');
  const DB={
    prepare(query){
      return {args:[],bind(...values){this.args=values;return this;},
        run(){return {results:sql.prepare(query).all(...this.args)};},
        async all(){return this.run();},
        async first(field){const row=sql.prepare(query).get(...this.args);return field?row?.[field]:row;}};
    },async batch(q){return q.map(s=>s.run());}
  };
  const env={DB,TOOL_REACH_KEY:'fixture-key'};
  const send=async (payload=record,override={},query='')=>{
    const req=new Request('https://api.coolcode.ca/share-office'+query,{method:'POST',
      headers:{Origin:'https://coolcode.ca','CF-Connecting-IP':'192.0.2.1',
        'User-Agent':'Mozilla/5.0 Chrome/127.0','Content-Type':'text/plain',...override},
      body:JSON.stringify(payload)});
    return (await worker.fetch(req,env)).status;
  };
  const records=()=>sql.prepare('SELECT * FROM sharing_records ORDER BY day,views DESC').all();
  return {sql,send,records};
}

test('third accepted external landing on one UTC day reveals its own office and domain only',async t=>{
  const {records,send}=fixture(t);
  assert.equal(await send(),204);
  assert.equal(await send(),204);
  const hidden=records()[0];
  assert.equal(hidden.domain,null);assert.equal(hidden.office,null);assert.equal(hidden.views,2);
  await send({...record,office:20331});
  await send({...record,domain:'github.com'});
  assert.ok(records().every(r=>r.domain===null&&r.office===null));
  await send();
  const shown=records()[0];
  assert.deepEqual({...shown},{day:'2027-01-02',code:hidden.code,...record,views:3});
  t.mock.timers.tick(60000);
  await send();
  const next=records().at(-1);
  assert.notEqual(next.code,hidden.code);assert.equal(next.domain,null);
  assert.equal(next.day,'2027-01-03');
});

test('malformed reports, internal referrals, bots, owner and privacy signals do not count',async t=>{
  const {records,send,sql}=fixture(t);
  for(const invalid of [{office:0},{office:29405},{office:'11370'},{office:1.1},{q:'private'},
    {domain:''},{domain:'coolcode.ca'},{domain:'m.facebook.com'},{domain:'github.com/user'},{domain:'foo@example.com'}])
    assert.equal(await send({...record,...invalid}),400);
  assert.equal(await send(record,{},'?office=1'),400);
  assert.equal(await send(record,{Origin:'https://another.example'}),403);
  assert.equal(await send(record,{'Content-Type':'application/json'}),415);
  for(const headers of [{DNT:'1'},{'Sec-GPC':'1'},{'User-Agent':'Googlebot/2.1'}])
    assert.equal(await send(record,headers),204);
  sql.prepare('INSERT INTO owner_traffic_exclusions VALUES(?,?,?,?,?)')
     .run('local',await exclusionTag('fixture-key','192.0.2.1'),4,launch,0);
  assert.equal(await send(),204);
  assert.deepEqual(records(),[]);
});

test('pressure and rate controls protect the separate measure',async t=>{
  const {records,send,sql}=fixture(t);
  for(const mode of ['low','reserve']){
    sql.prepare('INSERT OR REPLACE INTO d1_budget_days(day,mode) VALUES(?,?)').run('2027-01-02',mode);
    assert.equal(await send(),204);
    assert.deepEqual(records(),[]);
  }
  sql.exec('DELETE FROM d1_budget_days');
  for(let i=0;i<12;i++)assert.equal(await send(),204);
  assert.equal(await send(),429);
  assert.equal(records()[0].views,12);
  for(let i=0;i<255;i++)sql.prepare("INSERT INTO sharing_records VALUES('2027-01-02',?,NULL,NULL,1)").run('k'+i);
  const other={'CF-Connecting-IP':'192.0.2.2'};
  assert.equal(await send({...record,office:20331},other),204);
  assert.equal(await send(record,other),204);
  assert.equal(records().length,256);
  assert.equal(records()[0].views,13);
});
