import assert from 'node:assert/strict';
import test from 'node:test';
import {validateErrors} from '../admin/errors.mjs';
import {SERVICE} from '../assets/service.mjs';
import {sampleRoute,validateScheduled} from '../admin/scheduled-checks.mjs';

const now='2026-12-04T04:00:00Z';
const error={route:'/api/inspectiontrail/search',status:502,code:'inspection_source_changed',count:2,first_at:now,last_at:now,last_ok_at:null};
const report={generated_at:now,days:7,rows:[error],truncated:false};

test('private failures distinguish empty evidence from corrupt reports or the wrong window',()=>{
  assert.equal(validateErrors(report,7),report);
  assert.deepEqual(validateErrors({...report,rows:[]},7).rows,[]);
  assert.throws(()=>validateErrors(report,1));
  for (const change of [{status:200},{status:403},{count:-1},{last_at:'invalid'},{route:'/api/test?q=private'}]) {
    assert.throws(()=>validateErrors({...report,rows:[{...error,...change}]},7));
  }
  for (const status of [401,403]) {
    assert.doesNotThrow(()=>validateErrors({...report,rows:[{...error,status,code:'loc_http_'+status}]},7));
  }
});

test('scheduled checks require a real sample and allow network failures without HTTP status',()=>{
  const sample={name:'Public',ok:false,status:null,detail:'Unavailable',ms:300,since:now,last_ok:null,last_failure:now,consecutive:1};
  const data={schema:1,checked_at:now,run_id:'1',checks:[sample],events:[]};
  assert.equal(validateScheduled(data),data);
  for (const change of [{checks:[]},{events:[{}]},{checked_at:null},{schema:2}]) {
    assert.throws(()=>validateScheduled({...data,...change}));
  }
});

test('hourly examples distinguish external lookups from Worker routes and site checks',()=>{
  assert.equal(sampleRoute({tool:'inspectiontrail',url:SERVICE+'/api/inspectiontrail/search'}),'Via shared Worker');
  assert.equal(sampleRoute({tool:'nightfinder',url:'https://api.open-meteo.com/'}),'Outside shared Worker');
  assert.equal(sampleRoute({tool:null,url:SERVICE+'/health'}),'Site check');
  assert.equal(sampleRoute({tool:'blinklog',url:'https://coolcode.ca/blinklog/hum/'}),'CoolCode page');
  assert.equal(sampleRoute({tool:'unknown'}),'Tool check');
});

import {groupLookups,lookupState,explainLookup} from '../admin/lookup-diagnosis.mjs';
import {sumLookups,trafficNote,validTotals} from '../admin/lookup-totals.mjs';
test('group by route, distinguish shared refresh waits and keep ambiguous failures visible',()=>{
  const later={...error,last_ok_at:'2026-12-04T04:02:00Z'};
  const tied={...error,code:'invalid_source',last_ok_at:now};
  const other={...later,route:'/api/planehere/nearby',code:'refresh_in_progress',status:429};
  const groups=groupLookups([other,later,tied]);
  assert.equal(groups.length,2);
  assert.equal(groups[0].count,4);
  assert.equal(groups[0].open,2);
  assert.equal(lookupState(groups[0].rows[0]),'tied');
  assert.equal(explainLookup(tied).kind,'format');
  assert.match(explainLookup(other).title,/already running/);
  assert.equal(explainLookup({...error,code:'new_code'}).kind,'unknown');
});
test('count only measured outcomes and label older failures without assigning traffic',()=>{
  const daily={day:now.slice(0,10),first_at:now,hits:1,route:error.route,code:error.code,status:502,sample:1,elapsed_ms:700};
  const rows=[daily,{...daily,hits:3,status:200,code:'ok',sample:0,elapsed_ms:900}];
  assert.ok(validTotals(rows));
  assert.equal(validTotals([{...daily,hits:-1}]),false);
  assert.deepEqual(sumLookups(rows),{hits:4,ok:3,failed:1,samples:1,elapsed:1600,first:now});
  assert.match(trafficNote(rows,error),/1 without a breakdown/);
});

test('statistics history validates daily totals without accepting free text or malformed dates',()=>{
  const item={stage:'Tool reach',day:now.slice(0,10),last_at:now,failures:1};
  const next={...report,archive_at:now,recording:[item]};
  assert.equal(validateErrors(next,7),next);
  for(const bad of [{failures:-1},{stage:'URL?private=1'},{day:'2000-01-01'},{last_at:'broken'}])
    assert.throws(()=>validateErrors({...next,recording:[{...item,...bad}]},7));
});
