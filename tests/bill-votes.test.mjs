import test from 'node:test';
import assert from 'node:assert/strict';
import {elapsed, matchBills, timeline} from '../connections/bill-votes/model.mjs';

const law = ['C-5 · Example', '45-1', '', '', '2025-06-06', '2025-06-26', 10, 4, 6];
const vote = {session:'45-1', bill:'C-5', date:'2025-06-20', number:34, totals:[306,31,2]};

test('only an explicit session and bill match, including a later session reusing the number', () => {
  const later = [...law]; later[1] = '46-2';
  const matches = matchBills([law,later],[vote, {...vote,session:'46-2'}, {...vote,bill:'C-50'}, {...vote,bill:'',subject:'C-5'}]);
  assert.deepEqual(matches.map(b => b.votes.length), [1,1]);
  assert.throws(() => matchBills([law,law],[vote]));
  assert.throws(() => matchBills([law],[vote,vote]));
  assert.throws(() => matchBills([law],[{...vote,totals:[1,null,2]}]));
});

test('stage calendar uses UTC, joins votes on the same day and keeps cross-chamber readings distinct', () => {
  const [entry] = matchBills([law],[{...vote,number:33},vote]);
  const dates = timeline(entry);
  assert.deepEqual(dates.map(d => d.date),['2025-06-06','2025-06-16','2025-06-20','2025-06-26']);
  assert.deepEqual(dates[2].votes.map(v => v.number),[34,33]);
  assert.deepEqual(dates[3].stages,['Senate third reading','Royal assent']);
  assert.equal(elapsed(dates[0].date,dates[3].date),20);
});

test('same-day stages survive, missing intervals stop derivation, independent assent remains', () => {
  const row = ['S-200 · Example','46-1','','','2028-02-28','2028-03-01',0,'',1];
  const dates = timeline({bill:'S-200',row,votes:[]});
  assert.deepEqual(dates.map(d => d.stages),[['Senate first reading','Senate second reading'],['Royal assent']]);
  assert.equal(elapsed(row[4],row[5]),2);
  assert.equal(elapsed(row[4],row[4]),0);
  assert.equal(elapsed('',row[5]),null);
});
