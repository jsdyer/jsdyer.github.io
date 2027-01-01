import test from 'node:test';
import assert from 'node:assert/strict';
import {pressureModel, routeModel,target} from '../admin/worker-pressure.mjs';

const start = Date.UTC(2027,0,1), end = start + 3600000;
const report = {start, end,
  minutes:Array.from({length:60},(_,i)=>({account:7,visitor:6,singapore:i%2})),
  locations:[{code:'YVR',calls:330},{code:'SIN',calls:30}]};
const event = {route:'/event-backup',method:'POST',status:204,calls:22,singapore:11,sgSource:9,siteOrigin:18,repeats:4,pageviews:17};
const routes = {start,end,version:1,first:start+60000,rows:[event]};

test('pace includes every Worker. SIN is a subset of visitor API calls.', () => {
  const model = pressureModel(report);
  assert.deepEqual(model,{account:420,visitor:360,singapore:30,peak:59,pace:10080});
  assert.ok(model.pace > target);
  assert.ok(pressureModel({...report,minutes:report.minutes.map(m=>({...m,account:6}))}).pace < target);
});

test('an incomplete or inconsistent report stays unavailable', () => {
  for (const data of [null,{}, {...report,end:end-1}, {...report,minutes:report.minutes.slice(1)},
      {...report,locations:[{code:'SIN',calls:360}]},
      {...report,minutes:report.minutes.map(m=>({...m,singapore:7}))},
      {...report,minutes:report.minutes.map(m=>({...m,account:null}))}]) {
    assert.equal(pressureModel(data),null);
  }
});

test('route rows preserve preflights, HTTP rejections and duplicates as separate measures', () => {
  const opts = {...event,method:'OPTIONS',pageviews:0,repeats:0,calls:30};
  const error = {...event,status:403,pageviews:0,repeats:0};
  const expected = {rows:[opts,event,error],calls:74,options:30,errors:22};
  assert.deepEqual(routeModel({...routes,rows:[event,opts,error]},'1h'),expected);
  assert.deepEqual(routeModel({...routes,end:start+86400000,rows:[event,opts,error]},'24h'),expected);
  assert.deepEqual(routeModel({...routes,rows:[],first:null},'1h'),{rows:[]});
});

test('do not label missing route samples as a measured zero', () => {
  assert.equal(routeModel(routes,'24h'),null);
  for (const data of [null, {...routes,rows:[]},{...routes,rows:[event,event]}, {...routes,first:0},
      {...routes,first:null},{...routes,first:end}, {...routes,rows:[{...event,route:'/event?query'}]},
      {...routes,rows:[{...event,sgSource:null}]}, {...routes,rows:[{...event,singapore:23}]}]) {
    assert.equal(routeModel(data,'1h'),null);
  }
});

test('optional older route evidence exposes approved labels only',()=>{
  const legacy=[{kind:'preflight',format:'content-type',calls:12,sgSource:7,singapore:10}];
  const sample={...routes,rows:[event],legacy};
  assert.equal(routeModel(sample,'1h').legacy[0].label,'OPTIONS · content type');
  for(const bad of [{kind:'user content'},{format:'user header'},{calls:2}]){
    assert.equal(routeModel({...sample,legacy:[{...legacy[0],...bad}]},'1h').legacy,undefined);
  }
});
