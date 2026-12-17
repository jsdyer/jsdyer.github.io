import test from 'node:test';
import assert from 'node:assert/strict';
import {integrityData,integritySummary} from '../admin/integrity.mjs';
import {describe} from '../admin/overview.mjs';

const at='2026-12-16T02:00:00Z',now=Date.parse(at);
const catalog=[{id:'bus',title:'Bus tracker'},{id:'map',title:'Map'}];
const check={key:'first',url:'https://coolcode.ca/bus/status.json',label:'Stops',unit:'stops',baseline:['2026-12-16',100],observed:['2026-12-16',100]};
const make=()=>({checked_at:at,integrity:{version:1,checked_at:at,directory_warning:'',changed_definitions:[],recovered:[],expected_checks:1,
  tools:[{id:'bus',mode:'snapshot',checks:[structuredClone(check)],reconciled:true},{id:'map',mode:'local',checks:[]}]}});

test('distinguish coverage from findings and expire a saved pass',()=>{
  const data=integrityData(make(),catalog);
  assert.deepEqual([data.measured,data.counted,data.deep,data.flagged.length],[1,1,1,0]);
  assert.equal(describe('integrity',data,now).level,'quiet');
  assert.match(integritySummary(data,now).note,/1 of 2/);
  assert.equal(integritySummary(data,now+7200001).label,'Unknown');
  assert.match(integritySummary(data,now-301000).warning,/future/);
});

test('issues are grouped per tool and retain evidence even when stale',()=>{
  const input=make();
  Object.assign(input.integrity.tools[0].checks[0],{issues:['count fell to zero'],since:at,runs:2,observed:['2026-12-16',0]});
  input.integrity.tools[0].directory='Duplicate entry';
  const data=integrityData(input,catalog);
  assert.equal(data.flagged.length,1);
  assert.equal(data.active.length,2);
  assert.equal(integritySummary(data,now).level,'urgent');
  assert.match(integritySummary(data,now+8000000).text,/Bus tracker/);
});

test('missing, incomplete or inconsistent reports cannot give an all clear',()=>{
  assert.equal(integrityData({},catalog),null);
  for(const update of [d=>d.tools[0].checks.pop(),d=>d.tools.push(d.tools[0]),
    d=>d.tools[0].checks[0].observed=null,d=>d.tools[0].checks[0].observed[1]=-1,
    d=>d.tools[0].checks[0].issues=[],d=>d.checked_at='invalid']) {
    const report=make();update(report.integrity);
    assert.equal(integrityData(report,catalog),null);
  }
  const data=integrityData(make(),catalog.slice(0,1));
  assert.equal(integritySummary(data,now).level,'review');
  assert.match(integritySummary(data,now).text,/different tools/);
});

test('field descriptions work with older reports and reject malformed content', () => {
  const report=make();
  const row=report.integrity.tools[0].checks[0];
  row.scope='routes and stop names';
  assert.equal(integrityData(report,catalog).rows[0].checks[0].scope, row.scope);
  row.scope=['malformed'];
  assert.equal(integrityData(report,catalog),null);
});

test('count tools once and distinguish the scheduled subset from other gaps',()=>{
  const report=make(), d=report.integrity;
  report.rows=[{tool_ids:['bus','station']},{tool_ids:['station']}];
  const others=['station','archive'].map(id=>({id,title:id}));
  for(const {id} of others)d.tools.push({id,checks:[{...check,key:id}]});
  d.tools[0].checks[0].scope='stop IDs';
  d.tools[0].checks.push({...check,key:'same file'},{...check,key:'other file',url:'https://coolcode.ca/bus/index.json'});
  d.expected_checks=5;
  const view=integrityData(report,catalog.concat(others));
  assert.deepEqual([view.measured,view.deep,view.pending,view.scheduledPending,view.partial],[3,1,2,1,1]);
  const bus=view.rows.find(r=>r.id==='bus');
  assert.deepEqual([bus.covered,bus.files],[1,2]);
  assert.equal(view.rows.find(r=>r.id==='map').pending,false);
  const sameFile=structuredClone(report);
  sameFile.integrity.tools[0].checks.pop();
  sameFile.integrity.expected_checks--;
  assert.equal(integrityData(sameFile,catalog.concat(others)).partial,1);
  assert.equal(integrityData(make(),catalog).scheduledPending,null);
  d.tools[1].reconciled=true;
  assert.equal(integrityData(report,catalog.concat(others)),null);
});
