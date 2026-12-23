import test from 'node:test';
import assert from 'node:assert/strict';
import {scheduleSnapshot,scheduleHours} from '../admin/schedule-insights.mjs';

const entry = (next_schedule,status='recent')=>({
  execution:{next_schedule},output:{status},titles:['Tool A','Tool B']
});
const checked_at = '2026-12-31T23:15:00Z';

test('one next occurrence per workflow, ordered by UTC time across dates',()=>{
  const rows = [entry('2027-01-02T00:18:00Z'),entry('2026-12-31T20:30:00-04:00'),entry('2026-12-31T23:20:00Z')];
  const snapshot = scheduleSnapshot({checked_at,rows});
  assert.deepEqual(snapshot.days,['2026-12-31','2027-01-01','2027-01-02']);
  assert.deepEqual(snapshot.rows.map(item=>item.time),['23:20','00:30','00:18']);
  assert.equal(rows[0].execution.next_schedule,'2027-01-02T00:18:00Z');
  const {hours,peak} = scheduleHours(snapshot.rows);
  assert.equal(hours.length,24);
  assert.equal(peak,2);
  assert.equal(hours[0],2);
  assert.equal(hours[23],1);
  assert.equal(scheduleHours(snapshot.rows,'2027-01-01').hours[0],1);
});

test('date and check filters intersect and preserve workflow-only results',()=>{
  const time = '2027-01-01T00:10:00Z';
  const {rows} = scheduleSnapshot({checked_at,rows:[
    ...['invalid','unavailable','recent','not_configured','stale'].map(status=>entry(time,status)),
    entry('2027-01-02T00:20:00Z','stale')
  ]});
  assert.equal(scheduleHours(rows,'','unavailable').matches.length,2);
  assert.equal(scheduleHours(rows,'','not_configured').matches.length,1);
  assert.equal(scheduleHours(rows,'2027-01-02','stale').matches.length,1);
  assert.equal(scheduleHours(rows,'2027-01-02','recent').peak,0);
});

test('missing, zone-free and elapsed timestamps never enter the chart',()=>{
  const {rows,days} = scheduleSnapshot({checked_at,rows:[
    undefined,null,42,{},'bad','2027-01-05T01:15:00',checked_at,'2026-12-28T03:24:00Z'
  ].map(time=>entry(time))});
  assert.deepEqual(days,[]);
  const {hours,matches,unknown} = scheduleHours(rows);
  assert.equal(unknown,8);
  assert.equal(matches.length,8);
  assert.ok(hours.every(value=>value===0));
});

test('unknown times remain below dated entries and outside the date filter',()=>{
  const {rows} = scheduleSnapshot({checked_at,rows:[entry(null),entry('2027-01-01T00:01:00Z')]});
  assert.equal(rows[0].time,'00:01');
  assert.equal(scheduleHours(rows,'2027-01-01').unknown,0);
  assert.equal(scheduleHours(rows).unknown,1);
});
