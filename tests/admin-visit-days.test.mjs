import test from 'node:test';
import assert from 'node:assert/strict';
import {visitDays} from '../admin/visit-days.mjs';

const today='2026-12-30';
function row(day,starts,seconds){
  const sources=Object.fromEntries(['google','googleOther','bing','duckduckgo','other']
    .map(k=>[k,{starts:0,seconds:0}]));
  sources.bing={starts,seconds};
  return {day,starts,seconds,sources,first:1,returning:0,limited:day===today};
}

test('second tool opens can cross UTC midnight without estimating a rate or a unique audience',()=>{
  const data=visitDays({today,days:[row('2026-12-29',2,0),row(today,0,1)]});
  assert.equal(data.days[0].current,true);
  assert.equal(data.days[0].limited,true);
  assert.equal(data.days[0].seconds,1);
  assert.deepEqual(data.totals.find(r=>r.key==='bing'),{key:'bing',starts:2,seconds:1});
});

test('absent dates are not filled and malformed source aggregates fail closed',()=>{
  assert.deepEqual(visitDays({today,days:[]}).days,[]);
  const yesterday=row('2026-12-29',1,0);
  assert.equal(visitDays({today,days:[yesterday]}).days[0].current,false);
  for(const invalid of [{seconds:4},{day:'2027-01-01'},{first:-1},{sources:{}},{limited:'false'}]){
    assert.throws(()=>visitDays({today,days:[{...yesterday,...invalid}]}));
  }
  assert.throws(()=>visitDays({today,days:[yesterday,yesterday]}));
});
