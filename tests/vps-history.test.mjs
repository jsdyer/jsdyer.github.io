import {test} from 'node:test';
import assert from 'node:assert/strict';
import {historySeries} from '../admin/vps.mjs';

const start=Date.parse('2027-01-01T00:00:00Z'),step=60000;
const sample=(statements,peak,at)=>({statements,exactStatements:statements,peak,peakAt:at});
const data={seconds:45,reports:sample(90,40,start+14000),inbox:sample(45,20,start+47000),combined:sample(135,41,start+14000)};
const history={start,end:start+step*3,step,totals:data,rows:[
  {start,...data},
  {start:start+2*step,seconds:60,combined:sample(0,0,start+2*step)}
]};

test('Historical SQL peaks use the same second across both databases and retain missing periods',()=>{
  const {points,totals}=historySeries(history,'both');
  assert.deepEqual(points.map(p=>p.peak),[41,null,0]);
  assert.deepEqual(points.map(p=>p.average),[3,null,0]);
  assert.equal(totals.peakAt,start+14000);
  assert.equal(historySeries(history,'reports').totals.average,2);
  assert.equal(historySeries(history,'inbox').totals.peak,20);
});

test('Legacy totals never become per-second estimates and mixed averages use only timed statements',()=>{
  const older={seconds:0,legacy:true,combined:{statements:1500}};
  const {totals,points}=historySeries({...history,totals:{...data,legacy:true,
    combined:{...data.combined,statements:1635}},rows:[{start,...older}]},'both');
  assert.equal(totals.average,3);
  assert.equal(totals.statements,1635);
  assert.equal(points[0].average,null);
  assert.equal(points[0].peak,null);
  assert.equal(points[0].statements,1500);
  assert.throws(()=>historySeries({...history,step:0},'both'));
});
