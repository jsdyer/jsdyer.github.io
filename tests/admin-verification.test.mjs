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

test('catalogue drift preserves matching evidence without passing new or reassigned IDs',()=>{
  const r=fixture(), retired='former-tool';
  r.verification.tools[retired]={...r.verification.tools.example};
  r.verification.open.push({...r.verification.open[0],tool:retired,detail:'Former tool'});
  const current=[tool,{id:'added',title:'New tool'}];
  const d=verificationData(r,current);
  assert.equal(d.tools.example.collect,'failed');
  assert.equal(d.open.length,1);
  assert.equal(d.open[0].tool,tool.id);
  assert.equal(r.verification.open.length,2);
  assert.equal(Object.hasOwn(d.tools,retired),false);
  assert.ok(Object.values(d.tools.added).every(k=>k==='unknown'));
  assert.ok(d.missing.has('added'));
  const status=verificationSummary(d,Date.parse(at));
  assert.equal(status.level,'urgent');
  assert.match(status.warning,/1 of 2 current tools matched/);
  assert.match(status.warning,/1 finding on former IDs/);
  assert.equal(verificationData(r,[current[1]]),null);
  r.verification.tools[retired].source='bogus';
  assert.equal(verificationData(r,current),null);
});

test('a partial map with no active findings still calls for review',()=>{
  const r=fixture();
  r.verification.open=[];
  r.verification.tools.example.collect='pass';
  const d=verificationData(r,[tool,{id:'new',title:'New'}]);
  const status=verificationSummary(d,Date.parse(at));
  assert.equal(status.level,'review');
  assert.equal(status.label,'Partial');
  assert.match(status.warning,/1 awaiting a report/);
});
