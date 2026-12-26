import test from 'node:test';
import assert from 'node:assert/strict';
import {calendar,firstVisits,gapLabel,weekEnding} from '../admin/behaviour-model.mjs';

const day='2026-12-27',range=weekEnding(day);
const bot={family:'One',requests:1,bytes:14,success:1,redirects:0,status:{200:1},
  formats:{xml:1},directories:{},feeds:{notes:{checks:1,bins:[1,...Array(23).fill(0)],median:null}}};
const row={day,from:day+'T00:00:00Z',through:day+'T00:01:00Z',captured:day+'T00:04:00Z',
  previous:false,partial:false,sampled:false,closed:false,bots:[bot],races:[]};

test('calendar includes unsuppressed partial days and explicitly marks missing capture dates',()=>{
  assert.deepEqual(range,{start:'2026-12-25',end:day});
  assert.equal(weekEnding('2027-01-03').start,'2026-12-28');
  assert.throws(()=>weekEnding('2027-02-29'));
  const dates=calendar({version:1,days:[row]},range);
  assert.deepEqual(dates,[{day:'2026-12-25',missing:true},{day:'2026-12-26',missing:true},row]);
  assert.deepEqual(calendar({version:1,days:[]},range).map(r=>r.missing),[true,true,true]);
});
test('inconsistent or withheld data cannot render as owner observations',()=>{
  for (const days of [[row,row],[{...row,through:row.from}],[{...row,bots:[bot,bot]}],
    [{...row,bots:[{...bot,redirects:null}]}],[{...row,bots:[{...bot,feeds:{notes:{checks:1,bins:[1]}}}]}],
    [{...row,bots:[{...bot,directories:{lakeprofiles:{hits:1,distinct:2,unlisted:2,listed:0,repeats:0}}}]}]]) {
    assert.throws(()=>calendar({version:1,days},range));
  }
});
test('a gap needs 100 distinct outside records and compares coverage, not raw page counts',()=>{
  const gap=(listed,unlisted)=>gapLabel('flightweather',{listed,unlisted});
  assert.equal(gap(0,99),'');
  assert.equal(gap(0,100),'Complete gap');
  assert.equal(gap(1,869),'');
  assert.equal(gap(1,870),'Wide gap');
  assert.equal(gap(489,2880),'');
});
test('races keep ties and the earliest arrival under each name, including after filtering',()=>{
  const race=(family,minutes)=>({family,minutes,tool:'new-tool',since:row.from});
  const days=[{races:[race('A',3),race('C',5)]},{missing:true},{races:[race('A',7),race('B',3)]}];
  assert.deepEqual(firstVisits(days).map(r=>[r.family,r.place,r.minutes]),[['A',1,3],['B',1,3],['C',3,5]]);
  assert.equal(firstVisits(days,'C')[0].place,3);
});
