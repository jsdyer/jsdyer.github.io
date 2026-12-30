import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';

const fragment=name=>readFileSync(new URL('../services/cloudflare-visitor/'+name+'.js',import.meta.url),'utf8');
const source=`
  const dayMs=86400000,dayOf=date=>date.toISOString().slice(0,10);
  ${fragment('search-referrals')}
  ${fragment('d1-budget')}
  ${fragment('visit-days')}
  export {recordVisitDay,visitDaysReport,budgetSchema};`;
const {recordVisitDay,visitDaysReport,budgetSchema}=await import(
  'data:text/javascript;base64,'+Buffer.from(source).toString('base64'));

function setup(t){
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  const commands=[];
  const db={
    prepare(query){
      commands.push(query);
      return {args:[],bind(...args){this.args=args;return this;},
        run(){return {results:sql.prepare(query).all(...this.args)};}};
    },
    async batch(statements){return statements.map(statement=>statement.run());}
  };
  const changes=()=>sql.prepare('SELECT total_changes() AS n').get().n;
  const send=(input,time='2026-12-31T23:59:59Z')=>recordVisitDay(db,input,new Date(time));
  const read=async(time='2026-12-31T23:59:59Z')=>(await visitDaysReport(db,new Date(time))).body;
  return {sql,commands,changes,send,read};
}

test('unmarked and malformed events skip storage, and a clean database returns an empty report',async t=>{
  const {commands,send,read,changes}=setup(t);
  for(const input of [{},{visitDay:'2026-12-31'},{journeySource:'bing'},
    {journey:'second'},{journey:'second',journeySource:'__proto__'},
    {journey:'second',journeySource:['google']},{journey:'invalid',visitDay:true}])await send(input);
  assert.equal(commands.length,0);
  assert.deepEqual(await read(),{today:'2026-12-31',days:[]});
  assert.equal(changes(),0);
});

test('one row change per marked event, independent browser-day and tab counts, no identifying fields',async t=>{
  const {sql,changes,send,read}=setup(t);
  await send({visitDay:'first',journey:'start',searchSource:'bing',via:'bing.com',journeySource:'google',
    tool:'tariffbench',network:'192.0.2.4',address:'private',path:'/record',id:'unique-id'});
  assert.equal(changes(),1);
  await send({journey:'second',journeySource:'bing',searchSource:'google',via:'google.ca'});
  await send({visitDay:'return'});
  await send({visitDay:'return',journey:'second',journeySource:'unknown'});
  await send({journey:'start',searchSource:'duckduckgo',via:'google.com'});
  await send({journey:'start',searchSource:'id',via:'untrusted.example'});
  assert.equal(changes(),6);
  assert.deepEqual(await read(),{today:'2026-12-31',days:[
    {day:'2026-12-31',first:1,returning:2,starts:3,seconds:1,limited:false,
      sources:{google:{starts:0,seconds:0},googleOther:{starts:0,seconds:0},
        bing:{starts:1,seconds:1},duckduckgo:{starts:0,seconds:0},other:{starts:2,seconds:0}}}
  ]});
  const rows=sql.prepare('SELECT * FROM visit_days').all();
  assert.equal(rows.length,1);
  const [{day,...counts}]=rows;
  assert.equal(day,'2026-12-31');
  assert.equal(Object.keys(counts).length,12);
  assert.ok(Object.values(counts).every(Number.isSafeInteger));
});

test('all five groups survive UTC midnight, including more seconds than starts the following day',async t=>{
  const {send,read}=setup(t);
  const next='2027-01-01T00:00:00Z';
  for(const [source,via] of [['google','google.ca'],['googleOther','google.com'],
    ['duckduckgo','duckduckgo.com'],['bing','bing.com'],['other',undefined]]){
    await send({journey:'start',searchSource:source,via});
    await send({journey:'second',journeySource:source},next);
  }
  const {today,days}=await read(next);
  assert.equal(today,'2027-01-01');
  assert.deepEqual(days.map(d=>[d.day,d.first,d.returning,d.starts,d.seconds]),
    [['2027-01-01',0,0,0,5],['2026-12-31',0,0,5,0]]);
  for(const counts of Object.values(days[0].sources))assert.deepEqual(counts,{starts:0,seconds:1});
  for(const counts of Object.values(days[1].sources))assert.deepEqual(counts,{starts:1,seconds:0});
});

test('daily coverage flags use both budget transitions, and 30 UTC dates of display preserve older rows',async t=>{
  const {sql,send,read}=setup(t);
  sql.exec(budgetSchema);
  sql.exec(`INSERT INTO d1_budget_days(day,lowAt,reserveAt,burstAt) VALUES
    ('2026-12-31',0,NULL,NULL),('2026-12-30',NULL,123,NULL),('2026-12-29',NULL,NULL,123)`);
  for(let day=1;day<=32;day++)await send({visitDay:'first'},Date.UTC(2026,11,day));
  const {days}=await read();
  assert.equal(days.length,30);
  assert.equal(days[0].day,'2026-12-31');
  assert.equal(days.at(-1).day,'2026-12-02');
  assert.deepEqual(days.slice(0,4).map(d=>d.limited),[true,true,false,false]);
  assert.equal(sql.prepare('SELECT count(*) AS n FROM visit_days').get().n,32);
  assert.deepEqual((await read('2027-02-01T00:00:00Z')).days,[]);
});
