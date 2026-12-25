import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';

const code=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {recordAudience,readAudience,compactCounterDay,cohortBin,cohortKey}=await import('data:text/javascript;base64,'+
  Buffer.from(code+'\nexport {recordAudience,readAudience,compactCounterDay,cohortBin,cohortKey}').toString('base64'));
const day=compactCounterDay, secret='only-for-testing';
const relative=n=>new Date(Date.parse(day)+86400000*n).toISOString().slice(0,10);
function setup(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  const db={prepare(q){return {params:[],bind(...args){this.params=args;return this;},
    run(){return {results:sql.prepare(q).all(...this.params)};}};},
  async batch(rows){
    sql.exec('BEGIN');
    try{const result=rows.map(r=>r.run());sql.exec('COMMIT');return result;}
    catch(e){sql.exec('ROLLBACK');throw e;}
  }};
  const add=(id,{date=day,clear=true,canada=true,access=true}={})=>
    recordAudience(db,date,'192.0.2.'+id,secret,clear,canada,access);
  const read=(first=day,last=first)=>readAudience(db,first,last);
  const changes=()=>sql.prepare('SELECT total_changes() AS n').get().n;
  const row=(date=day)=>sql.prepare('SELECT * FROM audience_rollups WHERE day=?').get(date);
  return {sql,add,read,changes,row};
}

test('one warm day write keeps all four independent audience maps and preserves reporting thresholds',async t=>{
  const {sql,add,read,changes,row}=setup(t);
  assert.equal((await read()).audience,null);
  await add(1,{clear:false});
  const before=changes();
  await add(1);
  assert.equal(changes()-before,1);
  const saved=row(),key=await cohortKey(secret);
  for(const group of ['clear','access','canada','canadaAccess']){
    const bit=await cohortBin(key,'audience-v1|'+day+'|'+group+'|192.0.2.1');
    assert.deepEqual(JSON.parse(saved[group+'_marks']),{['w'+(bit>>>5)]:2**(bit%32)});
  }
  assert.doesNotMatch(JSON.stringify(saved),/192\.0\.2|only-for-testing/);
  await Promise.all([add(1),add(2),add(3),add(4)]);
  assert.equal((await read()).audience.canadaAccess,null);
  await add(5,{canada:false});
  await add(6,{access:false});
  const initial=(await read()).audience;
  assert.deepEqual([initial.measured,initial.clear,initial.access,initial.canada,initial.canadaAccess],[8,7,6,6,null]);
  assert.deepEqual(initial.unique,{clear:6,access:5,canada:5,canadaAccess:null});
  await add(7);
  const result=await read();
  assert.equal(result.audience.canadaAccess,6);
  assert.equal(result.audience.unique.canadaAccess,5);
  assert.equal(result.audienceDays[0].canadaAccess,6);
  assert.doesNotMatch(JSON.stringify(result),/marks|occupied|192\.0\.2|only-for-testing/);
  sql.exec('UPDATE audience_rollups SET clear_occupied=6554');
  assert.equal((await read()).audience.unique.clear,null);
});

test('archive reads cross the UTC boundary without counting a segment twice or retaining expired maps',async t=>{
  const {sql,add,read,row}=setup(t),old=relative(-1),next=relative(1);
  await add(1,{date:old});
  await add(1,{date:old});
  assert.equal((await read(old)).audience.unique.clear,1);
  await add(1);
  assert.equal(sql.prepare('SELECT count(*) n FROM audience_days WHERE marks IS NOT NULL').get().n,0);
  await add(1,{date:old});
  const both=await read(old,day);
  assert.deepEqual(both.audienceDays.map(r=>[r.day,r.measured,r.clear]),[[old,3,2],[day,1,1]]);
  assert.equal(both.audience,undefined);
  assert.equal(row(old),undefined);
  assert.equal(row().live,1);
  await read(day,next);
  const expired=row();
  assert.equal(expired.live,0);
  for(const k of Object.keys(expired).filter(k=>k.endsWith('_marks')))assert.equal(expired[k],null);
  await add(2);
  assert.deepEqual({...row()},{...expired,measured:2});
  assert.equal((await read()).audience.unique.clear,1);
  assert.equal(sql.prepare('SELECT count(*) n FROM audience_days WHERE marks IS NOT NULL').get().n,0);
});

test('late events cannot introduce marks for a day or segment the counter had never seen',async t=>{
  const {sql,add,read,row}=setup(t),old=relative(-1),later=relative(2);
  await add(1,{date:later});
  await add(2,{date:old});
  await add(3);
  assert.equal(row().live,0);
  assert.equal(row().measured,1);
  assert.equal(row().clear_marks,null);
  assert.equal(row().canadaAccess_marks,null);
  assert.equal(sql.prepare('SELECT count(*) n FROM audience_days WHERE marks IS NOT NULL').get().n,0);
  const result=await read(old,later);
  assert.deepEqual(result.audienceDays.map(r=>[r.day,r.measured,r.clear]),[[old,1,0],[day,1,0],[later,1,1]]);
  assert.equal(row(later).live,1);
});
