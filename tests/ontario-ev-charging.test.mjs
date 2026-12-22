import test from 'node:test';
import assert from 'node:assert/strict';
import {plans,session,vehicles} from '../connections/ontario-ev-charging/model.mjs';

test('keep battery EVs with a rated energy figure in the requested year',()=>{
  const v={id:'1',year:2026,make:'Example',model:'Test',kind:'electric',electric:16.9};
  const other={...v,id:'2',make:'A'};
  assert.deepEqual(vehicles([v,{...v,kind:'plugin'},{...v,electric:null},null,other,{...v,year:2025}],2026),[other,v]);
  assert.deepEqual(vehicles({},2025),[]);
});
test('one rounding step in tenths at the handoff, including half-tenths',()=>{
  assert.equal(session(16.9,80),13.5);
  assert.equal(session(16.9,50),8.5);
  assert.equal(session(19.3,50),9.7);
  for(const k of [NaN,'',null,0,1.25,-1,1001,1000])assert.throws(()=>session(16.9,k));
  for(const r of [NaN,0,null,'17',18.15])assert.throws(()=>session(r,80));
});
const sample={
  preset(h){return {mode:'add',start:h.startsWith('#evening')?17:0,duration:2,kwh:+h.split('=')[1]};},
  compare(_,s){
    // Fixed example outputs from Tariff Bench. Its own suite checks Ontario pricing.
    return {sessions:21,total:949.06,changed:283.5,costs:s.start===17?
      {tou:130.88761,tier:106.29472,ulo:195.92008}:
      {tou:103.10461,tier:106.29472,ulo:99.53008}};
  }
};
test('compare displayed household totals and preserve the fixed-plan saving independently',()=>{
  const {am,pm,delta}=plans(sample,[],{},13.5);
  assert.equal(delta,676);
  assert.equal(pm.cents.ulo-am.cents.ulo,9639);
  assert.equal(pm.cents.tier-am.cents.tier,0);
  assert.deepEqual([pm.hash,am.hash],['#evening&kwh=13.5','#overnight&kwh=13.5']);
});
test('reject a changed preset contract and incompatible energy totals',()=>{
  assert.throws(()=>plans({...sample,preset:()=>null},[],{},13.5));
  for(const override of [{sessions:20},{changed:0},{total:966},{costs:{tou:13,tier:14}}]){
    const model={...sample,compare(_,s){
      return {...sample.compare(_,s),...(s.start===0?override:{})};
    }};
    assert.throws(()=>plans(model,[],{},13.5));
  }
});
