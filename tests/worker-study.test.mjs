import test from 'node:test';
import assert from 'node:assert/strict';
import {workerStudy,checkedWorkerStudy,checkedWorkerWindow,archiveWorkerStudy} from '../services/cloudflare-edge/worker-study.mjs';
import {publicTrails} from '../services/cloudflare-edge/trails.mjs';
const day='2027-01-01';
const row=(hm,calls,singapore)=>({bucket:day+' '+hm+':00',calls,singapore});
const sample=[row('03:15',50,25),row('03:10',50,25),row('04:00',14,10),row('05:00',80,71)];
const windows={version:1,rows:[[788,60,100,60,65,45,50,null],[824,1,40,25,22,18,29,null],[1180,60,50,20,null,null,null,80]]};
test('reviewed platform pairs must fully account for the later Care Compass count',()=>{
  const panel={...structuredClone(windows),mix:Array.from({length:10},()=>[30,20])};
  panel.rows[2][7]=500;
  assert.deepEqual(checkedWorkerWindow(panel),panel);
  for(const mix of [null,panel.mix.slice(1),...[[9,41],[51,0],[30,21],['30',20],[30,20,'x']].map(pair=>[pair,...panel.mix.slice(1)])]){
    assert.throws(()=>checkedWorkerWindow({...panel,mix}));
  }
});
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
const followup={start:1329,end:1389,samples:200,post:100,options:60,postSG:50,optionsSG:30,
  views:55,suggestions:45,html:700,scripts:30,chrome:600};
const checks={start:1367,end:1427,plain:80,otherHeader:60,viewsSG:25,suggestionsSG:25,otherHeaderSG:30};
test('two later windows validate independently and expose only fixed aggregates',()=>{
  const panel={...windows,followup,checks};
  assert.deepEqual(checkedWorkerWindow({...windows,followup:{...followup,secret:'hidden'},
    checks:{...checks,headers:'hidden'}}),panel);
  for(const patch of [{start:1328},{end:1390},{samples:165},{post:99},{optionsSG:61},{postSG:95},
    {views:25},{chrome:699},{scripts:0},{html:Infinity},{suggestions:'45'},{options:120}]){
    assert.throws(()=>checkedWorkerWindow({...windows,followup:{...followup,...patch}}));
  }
  for(const patch of [{start:1368},{end:1426},{plain:54},{viewsSG:9},{otherHeaderSG:55},
    {suggestionsSG:80},{otherHeaderSG:true},{otherHeader:Number.MAX_SAFE_INTEGER+1}]){
    assert.throws(()=>checkedWorkerWindow({...windows,checks:{...checks,...patch}}));
  }
  assert.deepEqual(checkedWorkerWindow({...windows,checks}),{...windows,checks});
  assert.deepEqual(checkedWorkerWindow({...windows,followup}),{...windows,followup});
});
test('the existing close gate applies to all optional study panels',async()=>{
  const study=workerStudy(day,sample);
  const db={prepare:sql=>({bind:(lo,hi)=>({
    all:async()=>({results:sql.includes('edge_trails')&&lo<=day&&hi>=day?
      [{day,published:JSON.stringify({day,bots:[],workerWindow:{invalid:true}}),runs:JSON.stringify({day,workerStudy:study,best:[]})}]:[]}),
    first:async()=>({packet:JSON.stringify({...windows,followup,checks})})})})};
  assert.equal((await publicTrails(db,Date.parse('2027-01-02T23:59Z'))).days.length,0);
  const packet=(await publicTrails(db,Date.parse('2027-01-03T00:00Z'))).days[0];
  assert.deepEqual(packet.workerStudy,study);
  assert.deepEqual(packet.workerWindow,{...windows,followup,checks});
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
  const pulse={first:[200,824,70,50],later:[170,1183,40,40]};
  assert.deepEqual(checkedWorkerWindow({...panel,pulse:{...pulse,extra:'private'}}),{...panel,pulse});
  assert.deepEqual(checkedWorkerWindow({...windows,pulse}),{...windows,pulse});
  for(const first of [null,[200,824,70],[200,824,70,50,'extra'],[200,825,70,50],
    [200,824,70,67],[200,824,70,80],[79,824,70,50],[200,824,70,7]]){
    assert.throws(()=>checkedWorkerWindow({...panel,pulse:{...pulse,first}}));
  }
  for(const bad of [{start:1},{views:2},{optionsSG:52},{optionsSin:65}]){
    assert.throws(()=>checkedWorkerWindow({...panel,legacy:{...legacy,...bad}}));
  }
});
