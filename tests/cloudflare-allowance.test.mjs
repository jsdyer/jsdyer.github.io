import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {allowance, publicTrails} from '../services/cloudflare-edge/trails.mjs';

test('resource estimates use separate daily references with one decimal of precision',()=>{
  assert.deepEqual(allowance({rows_read:5000000,rows_written:100000,invocations:100000}),{version:1,reads:1000,writes:1000,calls:1000});
  assert.deepEqual(allowance({rows_read:8440650,rows_written:95920,invocations:null,batches:3537}),{version:1,reads:1688,writes:959,calls:null});
  assert.deepEqual(allowance({rows_read:0,rows_written:-5,invocations:1}),{version:1,reads:0,writes:null,calls:0});
  assert.equal(allowance({rows_read:null,rows_written:-5,invocations:'600'}),undefined);
});

test('usage waits for the closed date and omits raw counters and injected payloads',async(t)=>{
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(readFileSync(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8'));
  const db={prepare(q){
    const stmt=sql.prepare(q);
    return {bind(...args){return {all:()=>({results:stmt.all(...args)})};}};
  }};
  const day='2026-12-30', release=Date.parse(day)+2*86400000;
  const packet={day,bots:[],sampled:true,partial:false,allowance:{secret:27},timeGrid:{private:true}};
  sql.prepare('INSERT INTO edge_days(day,until_ms,limited,packed,published) VALUES(?,?,0,?,?)').run(day,release-86400000,'private',JSON.stringify(packet));
  sql.prepare('INSERT INTO edge_resource_days VALUES(?,?,?,?,?,?,?,?,?)').run(day,1234567,67891,1111,2222,2245231,51479,5904,11237);
  assert.equal((await publicTrails(db,release-1)).days.length,0);
  const days=(await publicTrails(db,release)).days;
  assert.deepEqual(days,[{day,bots:[],partial:false,sampled:true,allowance:{version:1,reads:449,writes:515,calls:59}}]);
  sql.exec('DELETE FROM edge_resource_days');
  assert.deepEqual((await publicTrails(db,release)).days,[{day,bots:[],partial:false,sampled:true}]);
});
