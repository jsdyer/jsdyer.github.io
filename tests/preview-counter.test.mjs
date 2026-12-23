import {test} from 'node:test';
import assert from 'node:assert/strict';
import worker from '../services/preview-counter/worker.mjs';

test('counter exposes only the aggregate, caches it and accepts no query or writes', async () => {
  const cache=new Map();let reads=0;
  globalThis.caches = {default:{match:async k => cache.get(k.url)?.clone(), put:async (k,r) => {cache.set(k.url,r);}}};
  const totals = {first:'2026-11-19',last:'2026-12-02',views:1730};
  const env = {COUNTS:{prepare(sql){
    assert.match(sql,/^SELECT MIN\(day\).*SUM\(total\).*FROM counts WHERE type='pageview' AND day (<|>=) \?$/);
    reads++;
    return {bind:split=>{
      assert.match(split,/^\d{4}-\d\d-\d\d$/);
      return {first:async()=>sql.endsWith('< ?')?{...totals,views:1729,other:'must stay private'}:
        {first:totals.last,last:totals.last,views:1}};
    }};
  }}};
  const get = (path,method='GET') => worker.fetch(new Request('https://example.org'+path,{method}),env,{waitUntil(){}});
  for (const path of ['/','/total?day=1','/admin/stats']) assert.equal((await get(path)).status,404);
  assert.equal((await get('/total','POST')).status,404);
  assert.equal(reads,0);
  for (let i=0;i<2;i++) { const response=await get('/total'); assert.equal(response.headers.get('cache-control'),'public, max-age=60'); assert.deepEqual(await response.json(),totals); }
  assert.equal(reads,2);
  cache.delete('https://example.org/total-v3');
  assert.deepEqual(await (await get('/total')).json(),totals);
  assert.equal(reads,3);
  cache.clear();
  env.COUNTS = null;
  assert.equal((await get('/total')).status,503);
  delete globalThis.caches;
});
