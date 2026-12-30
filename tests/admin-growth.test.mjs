import test from 'node:test';
import assert from 'node:assert/strict';
import {growthDays, recentGrowth, searchDays, matchingGoogle} from '../admin/growth-model.mjs';

const dates=['07','08','09','10','11','12'].map(d=>'2026-03-'+d);
const period={from:dates[0],through:dates.at(-1),days:dates.length};
const rows=dates.map((day,i)=>({
  day, current:i===5, partial:false, actionPartial:false, rule:'revised',
  opens:i*2, kept:i, held:i, actionIps:i, actionTools:i
}));
const data={...period,rows};

test('growth compares equal complete periods, averaging daily reach and omitting today',()=>{
  const daily=growthDays(data,period);
  const {size,earlier,later}=recentGrowth(daily,'kept');
  assert.equal(size,2);
  assert.deepEqual(earlier,{start:dates[1],end:dates[2],value:3});
  assert.deepEqual(later,{start:dates[3],end:dates[4],value:7});
  for(const key of ['actionIps','actionTools']){
    assert.equal(recentGrowth(daily,key).earlier.value,1.5);
    assert.equal(recentGrowth(daily,key).later.value,3.5);
  }
});

test('partial action coverage preserves measured values but stops automatic comparisons',()=>{
  const daily=growthDays(data,period);
  daily[4].actionPartial=true;
  assert.equal(daily[4].actionIps,4);
  assert.equal(recentGrowth(daily,'actionIps'),null);
  assert.equal(recentGrowth(daily,'kept').size,2);
  daily[3].rule='original';
  assert.equal(recentGrowth(daily,'kept'),null);
});

test('missing daily counts stay distinct from recorded zeros',()=>{
  const daily=growthDays({...data,rows:rows.filter((_,i)=>i!==3)},period);
  assert.equal(daily[0].kept,0);
  assert.equal(daily[3].kept,null);
  assert.equal(daily[3].actionIps,null);
  assert.equal(recentGrowth(daily,'kept'),null);
});

const referrals={...period,legacy:[{day:dates[1],duckduckgo:3,google:20}],
  rows:rows.map(({day,current},i)=>({
    day,current,partial:i===0,google:{total:12,opens:9,actions:2},
    googleOther:{total:4,opens:2,actions:1},duckduckgo:{total:3,opens:3,actions:0}
  }))};
const history={days:[0,1,3].map(i=>({date:dates[i],site:[i===1?0:1,43,6.3]}))};
test('Google compares only matching complete Pacific dates, even across the DST change',()=>{
  const {rows,legacy}=searchDays(referrals,period,history);
  assert.deepEqual(matchingGoogle(rows),{days:2,first:dates[1],last:dates[3],total:24,opens:18,actions:4,clicks:1});
  assert.equal(legacy[0].google,20);
  assert.equal(legacy[0].bing,null);
  assert.equal(rows[1].clicks,0);
  assert.equal(rows[2].clicks,null);
  assert.equal(rows[2].pending,false);
  assert.equal(rows[4].pending,true);
  assert.equal(rows[4].duckduckgo.actions,0);
  assert.equal(rows[4].googleOther.opens,2);
});

test('neither legacy UTC domains nor a missing search export supply a Pacific count',()=>{
  const {rows}=searchDays({...referrals,rows:[]},period,history);
  assert.equal(rows[1].google,null);
  assert.equal(matchingGoogle(rows),null);
  const unavailable=searchDays(referrals,period,null).rows;
  assert.equal(unavailable[0].google.opens,9);
  assert.equal(unavailable[0].clicks,null);
  assert.equal(matchingGoogle(unavailable),null);
});

test('reject ambiguous dates and impossible values',()=>{
  assert.throws(()=>growthDays({...data,rows:[...rows,rows[1]]},period));
  assert.throws(()=>growthDays({...data,rows:[{...rows[0],held:-1}]},period));
  assert.throws(()=>growthDays({...data,rows:[{...rows[0],kept:1}]},period));
  assert.throws(()=>searchDays({...data,rows:[{...rows[0],bing:{opens:2,total:1}}]},period));
});
