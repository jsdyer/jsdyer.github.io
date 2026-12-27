import assert from 'node:assert/strict';
import {test} from 'node:test';
import {activityReport, completions, gems, share} from '../admin/drawer-tool-activity.mjs';

const tool=(id,opens,uses)=>({id,title:id,opens,uses,features:[
  {id:'start',label:'Start quiz',count:uses,choices:[]},
  {id:'finish',label:'Finish quiz',count:Math.floor(uses/2),finishes:'start',choices:[]}
]});
function sample() {
  return {days:7,from:'2026-12-24',through:'2026-12-30',availableFrom:'2026-12-27',
    tools:[tool('A',6,4),tool('B',30,12),tool('C',2,2),tool('D',8,1),tool('E',16,12),tool('F',25,22)]};
}

test('the private view keeps only report fields and ranks options within each control',()=>{
  const data=sample();
  data.diagnostic='discard';
  data.tools[0].features[0].choices=[
    {id:'a',label:'Archival',count:1},{id:'b',label:'Current',count:4,other:'discard'}
  ];
  const report=activityReport(data,7);
  assert.equal(report.tools.length,6);
  assert.deepEqual(report.tools[0].features[0].choices,[
    {id:'b',label:'Current',count:4},{id:'a',label:'Archival',count:1}
  ]);
  assert.ok(!JSON.stringify(report).includes('discard'));
  assert.equal(report.availableFrom,'2026-12-27');
  assert.deepEqual(completions(report.tools).find(row=>row.title==='A'),
    {title:'A',label:'Start quiz → Finish quiz',starts:4,ends:2,rate:.5});
});

test('mismatched windows, duplicate keys, unmatched finishes and malformed counts are rejected',()=>{
  for (const mutate of [
    d=>d.days=30,d=>d.from='2026-12-23',d=>d.through='2026-12-32',d=>d.availableFrom='2027-01-01',
    d=>d.tools.push(d.tools[0]),d=>d.tools[0].features.push(d.tools[0].features[0]),
    d=>d.tools[0].opens=-1,d=>d.tools[0].features[1].finishes='unknown',
    d=>d.tools[0].features[0].choices=[{id:'a',label:'Option',count:1.1}]
  ]) {
    const data=sample();
    mutate(data);
    assert.throws(()=>activityReport(data,7),/Tool Activity/);
  }
  assert.throws(()=>activityReport(sample(),30),/Tool Activity/);
});

test('empty periods and mismatched boundary counts never become a misleading percentage',()=>{
  const data=sample();
  data.availableFrom=null;
  data.tools=[tool('A',0,0),tool('B',1,1)];
  data.tools[1].features[1].count=2;
  const report=activityReport(data,7);
  assert.deepEqual(completions(report.tools).map(r=>r.rate),[null,null]);
  assert.equal(share(0,8),0);
  assert.equal(share(5,5),1);
  assert.equal(share(6,5),null);
  assert.equal(share(0,0),null);
});

test('hidden gems require enough opens, below-median volume and at least one use per two opens',()=>{
  const {median,items}=gems(sample().tools);
  assert.equal(median,16);
  assert.deepEqual(items.map(t=>t.id),['A']);
  assert.deepEqual(gems([tool('A',7,7),tool('B',4,4),tool('C',8,9)]),{median:null,items:[]});
  assert.equal(gems([tool('A',8,4),tool('B',13,13)]).median,10.5);
  assert.equal(gems([tool('A',8,4),tool('B',13,13)]).items.length,1);
  assert.equal(gems([tool('A',8,4),tool('B',8,8)]).items.length,0);
});
