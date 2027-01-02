import {test} from 'node:test';
import assert from 'node:assert/strict';
import {series,storageTotals} from '../admin/vps.mjs';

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

test('operations adds storage and tables without entering the SQL workload',()=>{
  const files={reports:{bytes:100,walBytes:10,tables:7},inbox:{bytes:20,walBytes:3,tables:2}};
  assert.deepEqual(storageTotals(files,'both'),{bytes:133,tables:9,operations:false,atImport:false});
  files.operations={bytes:300,walBytes:9,tables:21,atImport:true};
  assert.deepEqual(storageTotals(files,'both'),{bytes:442,tables:30,operations:true,atImport:true});
  assert.deepEqual(storageTotals(files,'inbox'),{bytes:23,tables:2,operations:false,atImport:false});
  assert.deepEqual(series({...report,databases:files},'both','today').totals,[11,0,22,0]);
  files.operations=null;
  assert.deepEqual(storageTotals(files,'both'),{bytes:null,tables:null,operations:true,atImport:false});
  assert.equal(storageTotals(files,'reports').bytes,110);
});
