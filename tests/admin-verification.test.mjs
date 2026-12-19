import test from 'node:test';
import assert from 'node:assert/strict';
import {verificationData,verificationSummary} from '../admin/verification.mjs';
const at='2026-12-18T17:00:00Z', tool={id:'example',title:'Example'};
function fixture(){
  const steps={source:'unknown',collect:'failed',import:'pass',publish:'pass',page:'pass',visitor:'unknown'};
  const incident={tool:'example',stage:'collect',tier:3,detail:'Earlier copy',since:at,last:at,observations:1};
  return {checked_at:at,rows:[],integrity:{tools:[]},verification:{version:1,checked_at:at,
    tools:{example:steps},open:[incident],recovered:[],samples:{},delivery:{},editions:{}}};
}
test('missing, misleading or mismatched maps cannot give the all clear',()=>{
  assert.equal(verificationData(null,[tool]),null);
  assert.equal(verificationData(fixture(),[tool,{id:'new'}]),null);
  for (const mutate of [d=>d.version++,d=>d.checked_at='yesterday',d=>d.tools.example.source='fine',
    d=>d.open[0].observations=0,d=>d.open[0].stage='visitor',d=>d.open[0].stage='toString',
    d=>d.tools.example.collect='pass',d=>d.editions.example=[null]]){
    const r=fixture();mutate(r.verification);assert.equal(verificationData(r,[tool]),null);
  }
});
test('a report saved before rollout can only supply unknown render evidence',()=>{
  const r=fixture();
  assert.equal(verificationData(r,[tool]).tools.example.render,'unknown');
  assert.equal(r.verification.tools.example.render,undefined);
  r.verification.renders={example:{screens:{'360':'pass'},checked_at:at,detail:'Test'}};
  r.verification.tools.example.render='pass';
  assert.equal(verificationData(r,[tool]),null);
  r.verification.renders.example.screens['1280']='pass';
  assert.equal(verificationData(r,[tool]).tools.example.render,'pass');
});
test('overview separates week-old issues, incomplete coverage and stale reports',()=>{
  const d=verificationData(fixture(),[tool]);
  assert.equal(verificationSummary(d,Date.parse(at)).level,'urgent');
  assert.match(verificationSummary(d,Date.parse(at)).text,/at least a week/);
  assert.equal(verificationSummary(d,Date.parse(at)+7200001).label,'Unknown');
  assert.equal(verificationSummary(d,Date.parse(at)-300001).label,'Unknown');
});
