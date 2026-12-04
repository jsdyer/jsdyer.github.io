import test from 'node:test';
import assert from 'node:assert/strict';
import {describe} from '../admin/overview.mjs';

const at='2026-12-04T10:00:00Z', now=Date.parse(at);
test('unknown, stale and future reports cannot display a clean result',()=>{
  for(const key of ['samples','worker','outcomes','inbox']) {
    assert.equal(describe(key,undefined).level,'waiting');
    assert.equal(describe(key,null).level,'review');
  }
  const samples={checked_at:at,checks:[{ok:true}],events:[{ok:false}]};
  assert.equal(describe('samples',samples,now).level,'quiet');
  assert.equal(describe('samples',samples,now+7200001).label,'Overdue');
  assert.equal(describe('samples',samples,now-301000).label,'Check clock');
  samples.checks.push({name:'Example',ok:false,status:200,detail:'Invalid rows'});
  assert.match(describe('samples',samples,now).text,/HTTP 200.*Invalid rows/);
  assert.equal(describe('samples',samples,now).level,'urgent');
  assert.equal(describe('outcomes',{checked_at:at,rows:[]},now+10800001).label,'Overdue');
});

test('separate retained tests, simultaneous successes and later successes',()=>{
  const worker={generated_at:at,days:7,rows:[],tests:[{status:502}]};
  assert.equal(describe('worker',worker).level,'quiet');
  assert.match(describe('worker',worker).note,/1 retained test in Live errors/);
  worker.rows.push({route:'/api/test',last_at:at,last_ok_at:at,status:502,count:2});
  assert.equal(describe('worker',worker).level,'urgent');
  worker.rows[0].last_ok_at='2026-12-04T10:01:00Z';
  assert.equal(describe('worker',worker).label,'Later success');
  worker.truncated=true;
  assert.equal(describe('worker',worker).level,'review');
});

test('distinguish limited evidence from failures and keep private feedback text out',()=>{
  const report={checked_at:at,rows:[{status:'limited'}]};
  assert.equal(describe('outcomes',report,now).level,'review');
  report.rows.push({status:'attention',titles:['Trip Brief'],reasons:['Update failed']});
  assert.match(describe('outcomes',report,now).text,/Trip Brief.*Update failed/);
  assert.equal(describe('outcomes',report,now).level,'urgent');
  const inbox=describe('inbox',[{status:'resolved'},{status:'open',description:'private'}]);
  assert.equal(inbox.label,'1 open');
  assert.doesNotMatch(JSON.stringify(inbox),/private/);
});

test('late runs with recent data stay visible without displacing a failed download',()=>{
  const delayed={status:'attention',titles:['Border Pulse'],execution:{due_unobserved:true},
    output:{status:'recent'},reasons:['No scheduled/manual run observed for the latest due time']};
  const report={checked_at:at,rows:[delayed]};
  assert.equal(describe('outcomes',report,now).level,'review');
  report.rows.push({status:'attention',titles:['Lobby Trail'],reasons:['Download failed']});
  const summary=describe('outcomes',report,now);
  assert.equal(summary.level,'urgent');
  assert.match(summary.text,/Lobby Trail/);
  assert.match(summary.note,/1 late run/);
});
