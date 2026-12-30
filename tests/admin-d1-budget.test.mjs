import test from 'node:test';
import assert from 'node:assert/strict';
import {budgetSummary} from '../admin/d1-budget.mjs';

const now='2026-12-30T17:00:00Z',today='2026-12-30';
const sample={day:today,checked:Date.parse(now),mode:'low',rowsRead:4500000,rowsWritten:33000,
  lowAt:Date.parse(now),reserveAt:null,burstAt:null};
const packet=row=>({now,today,days:[{...sample,...row}]});

test('D1 compares row usage against independent account limits and respects the saved mode',()=>{
  const summary=budgetSummary(packet());
  assert.equal(summary.status,'low');
  assert.deepEqual(summary.usage.map(s=>s.left),[500000,67000]);
  const high=budgetSummary(packet({rowsRead:100,rowsWritten:100004,mode:'reserve',reserveAt:sample.checked}));
  assert.equal(high.status,'reserve');
  assert.deepEqual(high.usage.map(s=>s.left),[4999900,0]);
  assert.equal(budgetSummary(packet({rowsRead:1})).status,'low');
});

test('a saved snapshot goes stale after 35 minutes and expires at midnight even in an open tab',()=>{
  const ms=35*60000;
  assert.equal(budgetSummary(packet(),ms).status,'low');
  assert.equal(budgetSummary(packet(),ms+1).status,'stale');
  const late='2026-12-30T23:58:00Z';
  const report={...packet({checked:Date.parse(late)}),now:late};
  assert.equal(budgetSummary(report).expiresIn,120000);
  assert.equal(budgetSummary(report,120000).status,'missing');
  assert.deepEqual(budgetSummary(report,120000).usage.map(s=>s.left),[null,null]);
});

test('missing or incomplete readings never show an all-clear or borrow a previous day',()=>{
  assert.equal(budgetSummary({now,today,days:[]}).status,'missing');
  const old=packet({day:'2026-12-19',checked:Date.parse('2026-12-19T13:00:00Z'),lowAt:null,mode:'normal'});
  assert.equal(budgetSummary(old).status,'missing');
  const burst=packet({checked:null,rowsRead:null,rowsWritten:null,mode:'normal',lowAt:null,burstAt:sample.checked});
  assert.equal(budgetSummary(burst).status,'missing');
  assert.equal(budgetSummary(burst).today.burstAt,sample.checked);
  assert.equal(budgetSummary(packet({rowsWritten:null})).status,'missing');
});

test('reject invalid dates, counts, modes and duplicate readings',()=>{
  for(const row of [{mode:'toString'},{checked:sample.checked+60000},{day:'2026-12-29'},
    {rowsRead:-1},{rowsWritten:'0'},{burstAt:1}])assert.throws(()=>budgetSummary(packet(row)));
  assert.throws(()=>budgetSummary({now,today,days:[sample,sample]}));
});
