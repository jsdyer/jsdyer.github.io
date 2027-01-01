import {test} from 'node:test';
import assert from 'node:assert/strict';
import {series} from '../admin/vps.mjs';

const asOf=Date.parse('2027-01-01T00:15:05Z');
const sample=n=>({statements:n,rowsReturned:0,rowsChanged:n*2,errors:0});
const row=(n,start)=>({start,reports:sample(n),inbox:sample(1)});
const report={asOf,workload:{days:{'2026-12-31':row(20),'2027-01-01':row(10)},
  buckets:[row(6,asOf-1805000),row(3,asOf-5000)]}};
test('VPS charts separate missing periods from idle periods across UTC midnight',()=>{
  const today=series(report,'both','today');
  assert.deepEqual(today.totals,[11,0,22,0]);
  assert.deepEqual(today.points.map(p=>p.values[1]),[null,0]);
  const last=series(report,'reports','24');
  assert.equal(last.points.length,96);
  assert.deepEqual(last.totals,[9,0,18,0]);
  assert.deepEqual(series(report,'inbox','7').totals,[2,0,4,0]);
  assert.deepEqual(series(report,'both','30').totals,[32,0,64,0]);
});
test('VPS workload starts unknown and requires both sources for a combined measurement',()=>{
  assert.deepEqual(series({asOf},'both','today').totals,[null,null,null,null]);
  const single={asOf,workload:{days:{'2027-01-01':{reports:sample(2)}}}};
  assert.equal(series(single,'both','7').totals[0],null);
  assert.equal(series(single,'reports','7').totals[0],2);
});
