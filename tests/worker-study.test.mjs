import test from 'node:test';
import assert from 'node:assert/strict';
import {workerStudy,checkedWorkerStudy,checkedWorkerWindow,archiveWorkerStudy} from '../services/cloudflare-edge/worker-study.mjs';
import {publicTrails} from '../services/cloudflare-edge/trails.mjs';
const day='2027-01-01';
const row=(hm,calls,singapore)=>({bucket:day+' '+hm+':00',calls,singapore});
const sample=[row('03:15',50,25),row('03:10',50,25),row('04:00',14,10),row('05:00',80,71)];
const windows={version:1,rows:[[788,60,100,60,65,45,50,null],[824,1,40,25,22,18,29,null],[1180,60,50,20,null,null,null,80]]};
test('aggregate the correct minutes, no implied zero and no small residuals',()=>{
  const data=workerStudy(day,sample);
  assert.deepEqual(data.hours.slice(2,6),[null,100,14,80]);
  assert.deepEqual(data.singapore.slice(2,6),[null,50,null,null]);
  assert.deepEqual(data.peak,{minute:300,calls:80,singapore:null});
  assert.equal(workerStudy(day,sample.slice(0,2)).peak.minute,190);
  assert.throws(()=>workerStudy(day,[sample[0],sample[0]]));
  assert.throws(()=>workerStudy('2027-01-02',sample));
  assert.throws(()=>checkedWorkerStudy({...data,peak:{minute:190,calls:50,singapore:47}}));
  assert.deepEqual(checkedWorkerWindow({...windows,secret:true}),windows);
  const bad=structuredClone(windows);bad.rows[1][4]=62;
  assert.throws(()=>checkedWorkerWindow(bad));
});
test('the existing close gate applies to both optional study panels',async()=>{
  const study=workerStudy(day,sample);
  const db={prepare:sql=>({bind:(lo,hi)=>({
    all:async()=>({results:sql.includes('edge_trails')&&lo<=day&&hi>=day?
      [{day,published:JSON.stringify({day,bots:[],workerWindow:{invalid:true}}),runs:JSON.stringify({day,workerStudy:study,best:[]})}]:[]}),
    first:async()=>({packet:JSON.stringify(windows)})})})};
  assert.equal((await publicTrails(db,Date.parse('2027-01-02T23:59Z'))).days.length,0);
  const packet=(await publicTrails(db,Date.parse('2027-01-03T00:00Z'))).days[0];
  assert.deepEqual(packet.workerStudy,study);
  assert.deepEqual(packet.workerWindow,windows);
});
test('the collector only asks for closed days, throttles attempts and updates one missing panel',async()=>{
  const storage=new Map();storage.put=storage.set;
  let writes=0;
  const env={ANALYTICS_SQL:{async query({params}){
    assert.equal(params.start,day+'T00:00:00.000Z');assert.equal(params.script,'coolcode-visitor-api');
    return {data:sample};
  }},ARCHIVE:{prepare:sql=>({bind:(arg,k)=>({all:async()=>({results:[{day}]}),run:async()=>{
    assert.match(sql,/IS NULL/);assert.equal(k,day);assert.equal(JSON.parse(arg).hours[3],100);writes++;
  }})})}};
  for(const t of ['00:59','01:00','01:15'])await archiveWorkerStudy(env,storage,Date.parse('2027-01-02T'+t+'Z'));
  assert.equal(writes,1);
});
test('the optional route sample releases fixed numeric fields only and enforces small complements',()=>{
  const legacy={start:1246,end:1262,post:60,options:55,postSin:21,optionsSin:23,postSG:21,optionsSG:26,views:28};
  const panel={...windows,legacy};
  assert.deepEqual(checkedWorkerWindow({...windows,legacy:{...legacy,secret:'redact'}}),panel);
  for(const bad of [{start:1},{views:2},{optionsSG:52},{optionsSin:65}]){
    assert.throws(()=>checkedWorkerWindow({...panel,legacy:{...legacy,...bad}}));
  }
});
