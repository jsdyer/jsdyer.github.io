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
  assert.equal(sampleRoute({tool:'unknown'}),'Tool check');
});
