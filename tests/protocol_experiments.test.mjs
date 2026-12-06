import test from 'node:test';
import assert from 'node:assert/strict';
import {models as m} from '../protocol-cabinet/experiments/model.mjs';

test('an answer can be reused until its original TTL expires',()=>{
  assert.match(m.dns({ttl:30,elapsed:29}).headline,/old address/);
  assert.match(m.dns({ttl:30,elapsed:30}).headline,/Both/);
});
test('fresh reuse, revalidation and replacement produce distinct outcomes',()=>{
  assert.match(m.http({age:9,logo:'green'}).headline,/no new request/);
  assert.match(m.http({age:10,logo:'blue'}).headline,/304/);
  assert.match(m.http({age:10,logo:'green'}).headline,/200 kB/);
});
test('mail waits until the next retry including an exact boundary',()=>{
  assert.match(m.smtp({recovery:30,interval:30}).headline,/12:30 UTC · 0 min/);
  assert.match(m.smtp({recovery:31,interval:30}).headline,/13:00 UTC · 29 min/);
});
test('reusing the connection removes both setup trips',()=>{
  const args={rtt:70,work:40};
  const fresh=m.tcp({...args,connection:'new'}), reuse=m.tcp({...args,connection:'reuse'});
  assert.match(fresh.headline,/^250 ms/);
  assert.match(reuse.headline,/^110 ms/);
  assert.deepEqual(reuse.bars.map(x=>x[1]),[0,0,70,40]);
});
