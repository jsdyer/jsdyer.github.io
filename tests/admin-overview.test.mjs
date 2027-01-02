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
  assert.equal(describe('samples',samples,now+7200001).warning.startsWith('Overdue'),true);
  assert.equal(describe('samples',samples,now-301000).warning.startsWith('Check the clock'),true);
  samples.checks.push({name:'Example',ok:false,status:200,detail:'Invalid rows'});
  assert.match(describe('samples',samples,now).text,/HTTP 200.*Invalid rows/);
  assert.equal(describe('samples',samples,now).level,'urgent');
  assert.equal(describe('outcomes',{checked_at:at,rows:[]},now+10800001).warning.startsWith('Overdue'),true);
});

test('separate retained tests, simultaneous successes and later successes',()=>{
  const worker={generated_at:at,days:7,rows:[],tests:[{status:502}]};
  assert.equal(describe('worker',worker).level,'quiet');
  assert.match(describe('worker',worker).note,/1 retained test in Live errors/);
  worker.rows.push({route:'/api/test',last_at:at,last_ok_at:at,status:502,count:2});
  assert.equal(describe('worker',worker).level,'urgent');
  worker.rows[0].last_ok_at='2026-12-04T10:01:00Z';
  assert.equal(describe('worker',worker).label,'0 routes to check');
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
  assert.match(summary.text,/1 late with recent data/);
});

test('overdue evidence keeps numerical counts and cannot imply a current outage or recovery',()=>{
  const later=now+290*60000;
  const sample=describe('samples',{checked_at:at,checks:[{name:'Archive',ok:false,status:504,detail:'HTTP 504'}]},later);
  assert.equal(sample.label,'1 failed');
  assert.equal(sample.text,'Archive (HTTP 504)');
  assert.match(sample.warning,/Overdue.*4h 50m/);
  const rows=Array.from({length:5},(_,i)=>({status:'attention',titles:['Tool '+i],reasons:[]}));
  rows.push(...Array(6).fill({status:'limited'}),{status:'running'},{status:'checked'});
  const old=describe('outcomes',{checked_at:at,rows},later);
  assert.equal(old.label,'5 issues');
  assert.match(old.text,/5 to inspect · 6 with incomplete evidence/);
  assert.match(old.note,/13 workflows · 1 running/);
  assert.equal(old.label,describe('outcomes',{checked_at:at,rows},now).label);
  assert.match(old.warning,/Overdue/);
  assert.equal(describe('outcomes',{checked_at:at,rows:[{status:'limited'}]},now).label,'Check evidence');
  const passed=describe('outcomes',{checked_at:at,rows:[{status:'checked'}]},later);
  assert.equal(passed.level,'review');
  assert.equal(passed.label,'None flagged');
  assert.match(passed.warning,/Overdue/);
});

test('worker group count stays distinct from attempts and stored tests',()=>{
  const row={route:'/api/archive',last_at:at,last_ok_at:null,status:504,count:6};
  const data={generated_at:at,days:7,rows:[row,{...row,count:28,last_ok_at:'2026-12-05T10:00:00Z'}],tests:[{},{}]};
  const summary=describe('worker',data,now);
  assert.equal(summary.label,'1 route to check');
  assert.match(summary.note,/34 failed requests across 1 route/);
  assert.match(summary.note,/2 retained tests/);
  assert.equal(describe('worker',{...data,truncated:true},now).label,'≥ 1 route to check');
});

test('statistics failures and missed schedules surface even with no failed lookups',()=>{
  const worker={generated_at:at,days:7,rows:[],recording:[],archive_at:null};
  assert.equal(describe('worker',worker).level,'review');
  worker.archive_at=new Date(now-46*60000).toISOString();
  assert.match(describe('worker',worker).warning,/archive schedule/);
  worker.archive_at=new Date(now-15*60000).toISOString();
  assert.equal(describe('worker',worker).level,'quiet');
  worker.recording.push({stage:'Audience',failures:2});
  assert.equal(describe('worker',worker).label,'Check statistics');
  assert.match(describe('worker',worker).warning,/2 failed statistics operations/);
});

test('an unreachable archive is not reported as a missed schedule',()=>{
  const data={generated_at:at,days:7,rows:[],recording:[],archive_at:null,archive_source:'vps',archive_unavailable:true};
  const status=describe('worker',data);
  assert.equal(status.level,'review');
  assert.match(status.warning,/VPS archive status unavailable/);
  assert.doesNotMatch(status.warning,/schedule/);
});
