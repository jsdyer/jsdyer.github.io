import assert from 'node:assert/strict';
import {test} from 'node:test';
import {airportIds} from './airport-order.mjs';
import {DAY} from './history.mjs';
import {advanceSweeps,releaseSweeps} from './sweeps.mjs';
import {classify} from './labels.mjs';

const day='2027-01-01', start=Date.parse(day), minute=60000;
const time=i=>start+i*minute;
const airports=i=>'/flightweather/airports/'+airportIds[i]+'/';
const row=(m,path,ua='MirendilBot/1.0',count=1,extra={})=>({
  dimensions:{datetimeMinute:new Date(time(m)).toISOString(),clientRequestHTTPMethodName:'GET',
    edgeResponseStatus:200,userAgent:ua,clientRequestPath:path,...extra},
  count,avg:{sampleInterval:count}
});
const sequence=(length,count,fn=(m,i)=>row(m,airports(m*count+i)))=>
  Array.from({length},(_,m)=>Array.from({length:count},(_,i)=>fn(m,i))).flat();
const run=(rows,length=3)=>advanceSweeps(null,start,time(length),rows);
const packet=(requests=130)=>({day,bots:[{family:'MirendilBot',tools:[{tool:'flightweather',requests}]}]});
const ordered={family:'MirendilBot',tool:'flightweather',requests:120,distinct:120,minutes:3,ordered:true};

test('directory order is independently observed across minutes, independent of row order',()=>{
  const rows=sequence(3,40);
  const state=run(rows.reverse());
  assert.deepEqual(state.best,[ordered]);
  assert.equal(state.partial,false);
  assert.equal(state.sampled,false);
  const labels=rows.map(({dimensions:d})=>classify(d.clientRequestPath,d.userAgent,d.edgeResponseStatus));
  assert.deepEqual(advanceSweeps(null,start,time(3),rows,labels),state);
  assert.throws(()=>advanceSweeps(null,start,time(3),rows,labels.slice(1)));
  const backwards=run(sequence(3,40,(m,i)=>row(m,airports((2-m)*40+i))));
  assert.deepEqual(backwards.best,[{...ordered,ordered:false}]);
  const interleaved=run(sequence(3,40,(m,i)=>row(m,airports(i*3+m))));
  assert.deepEqual(interleaved.best,[{...ordered,ordered:false}]);
  assert.deepEqual(run(sequence(3,40,(m,i)=>row(m,airports(i)))).best,[]);
  assert.deepEqual(run(sequence(3,40,(m,i)=>row(m,airports(40*m+i),undefined,3))).best,[]);
});

test('private slot ages survive split minutes without double-counting paths or publishing working state',()=>{
  const rows=sequence(3,40);
  const first=advanceSweeps(null,start,time(1)+15000,rows.slice(0,50));
  assert.equal(first.pending.length,1);
  assert.deepEqual(first.best,[]);
  const second=advanceSweeps(JSON.parse(JSON.stringify(first)),first.until,time(2)+23000,rows.slice(50,89));
  assert.deepEqual(second.best,[]);
  const last=advanceSweeps(JSON.parse(JSON.stringify(second)),second.until,time(3),rows.slice(89));
  assert.deepEqual(last,run(rows));
  const spanning=run([...rows,...rows.slice(0,10)]);
  assert.deepEqual(spanning.best,[{...ordered,requests:130}]);
  const closed=advanceSweeps(last,time(3),start+DAY,[]);
  assert.deepEqual(closed.active,[]);
  assert.equal(closed.pending,null);
  assert.deepEqual(closed.best,[ordered]);
  assert.deepEqual(releaseSweeps(closed,packet()),[ordered]);
});

test('gaps, fractional starts, weak minutes, a two-minute spike or a change of family break the run',()=>{
  const rows=sequence(3,40);
  const first=run(rows.slice(0,40),1);
  assert.deepEqual(advanceSweeps(first,time(2),time(3),rows.slice(80)).best,[]);
  assert.equal(advanceSweeps(first,time(2),time(3),rows.slice(80)).partial,true);
  const partial=advanceSweeps(null,start+1,start+2,rows.slice(0,10));
  assert.equal(partial.partial,true);
  assert.deepEqual(advanceSweeps(partial,start+2,time(3),rows.slice(10)).best,[]);
  assert.deepEqual(run(sequence(2,100)).best,[]);
  assert.deepEqual(run(sequence(3,60,(m,i)=>row(m,airports(m*60+(m===1?i%4:i))))).best,[]);
  assert.deepEqual(run(sequence(3,60,(m,i)=>row(m,airports(m*60+i),m===1?'Googlebot':'ShapBot'))).best,[]);
  assert.deepEqual(run(sequence(4,40).filter(r=>Date.parse(r.dimensions.datetimeMinute)!==time(2)),4).best,[]);
});

test('generic record paths yield conservative diversity bounds without retaining URL, agent or query',()=>{
  const state=run(sequence(4,50,(m,i)=>row(m,'/lakeprofiles/stocking/PRIVATE-'+m+'-'+i+'.json?PERSON',
    'Googlebot/1.0 (TOKEN)',i<10?2:1)),4);
  assert.equal(state.sampled,true);
  assert.equal(state.best.length,1);
  const hit=state.best[0];
  assert.equal(hit.family,'Googlebot');
  assert.equal(hit.tool,'lakeprofiles');
  assert.equal(hit.requests,240);
  assert.equal(hit.minutes,4);
  assert.equal(hit.ordered,false);
  assert.ok(hit.distinct>=100 && hit.distinct<=200);
  assert.doesNotMatch(JSON.stringify(state),/PRIVATE|PERSON|TOKEN|stocking|HTTP|\.json|1\.0/);
  const queryOnly=sequence(3,50,(m,i)=>row(m,'/lakeprofiles/stocking/one/?id='+m+'-'+i));
  assert.deepEqual(run(queryOnly).best,[]);
});

test('only known airport paths qualify for order, never a query string, API, error, or asset load',()=>{
  const rows=sequence(3,40,(m,i)=>{
    const path=airports(m*40+i);
    return [row(m,'/flightweather/airports/999999999/?path='+path),
      row(m,'/flightweather/airports/?path='+path),row(m,airports(1)+'?path='+path),
      row(m,path,'Mozilla'),row(m,path,'OtherBot'),row(m,path,'ChatGPT-User'),
      row(m,path,'CoolCodeCheck/1.0'),row(m,path,undefined,1,{clientRequestHTTPMethodName:'HEAD'}),
      row(m,path,undefined,1,{edgeResponseStatus:404}),row(m,'/robotwatch'+path),
      row(m,'/notacataloguetool'+path),row(m,path+'image.png'),row(m,'/flightweather/../'+path)];
  }).flat();
  assert.deepEqual(run(rows).best,[]);
});

test('checkpoint and UTC day bounds leave a small reproducible state on broad traffic',()=>{
  const rows=sequence(22,25);
  const state=run(rows,22);
  assert.deepEqual(state.best,[{...ordered,minutes:20,requests:500,distinct:500}]);
  const groups=['Googlebot','ShapBot','RiverBot','Bingbot','GPTBot','ClaudeBot','MirendilBot'];
  const capped=run(sequence(3,40,(m,i)=>groups.map(ua=>row(m,airports(m*40+i),ua))).flat());
  assert.equal(capped.active.length,6);
  assert.equal(capped.partial,true);
  assert.ok(JSON.stringify(capped).length<40000);
  const head=sequence(1,10,(m,i)=>groups.map(ua=>[row(m,airports(i),ua),row(m,'/lakeprofiles/data/'+i+'.json',ua)])).flat(2);
  const over=advanceSweeps(null,start,start+15000,head);
  assert.equal(over.pending,null);
  assert.equal(over.partial,true);
  assert.deepEqual(advanceSweeps(over,over.until,time(3),sequence(3,40)).best,[]);
});

test('release matches existing safe daily groups and omits potentially revealing small complements',()=>{
  const state=run(sequence(3,40));
  assert.deepEqual(releaseSweeps(state,packet()),[ordered]);
  assert.deepEqual(releaseSweeps(state,packet(120)),[ordered]);
  assert.deepEqual(releaseSweeps(state,packet(119)),[]);
  assert.deepEqual(releaseSweeps(state,packet(129)),[]);
  assert.deepEqual(releaseSweeps(state,{...packet(),day:'2026-12-31'}),[]);
  assert.deepEqual(releaseSweeps(state,{day,bots:[]}),[]);
  assert.deepEqual(releaseSweeps(null,packet()),[]);
  const malformed=[{distinct:115},{family:'Private'},{minutes:1},{minutes:21},
    {ordered:'yes'},{tool:'robotwatch'},{requests:Infinity},{distinct:121},{distinct:0}];
  for(const patch of malformed)
    assert.deepEqual(releaseSweeps({...state,best:[{...ordered,...patch}]},packet()),[]);
  assert.deepEqual(releaseSweeps({...state,best:[{...ordered,private:'secret'},ordered]},packet()),[ordered]);
});

test('overlap, truncation, malformed buckets, counts and day crossings fail closed',()=>{
  const state=run([]);
  assert.throws(()=>advanceSweeps(state,time(2),time(4),[]));
  assert.throws(()=>advanceSweeps(null,start,start+DAY+1,[]));
  assert.throws(()=>run(Array(5000).fill({})));
  assert.throws(()=>run([row(3,airports(0))]));
  assert.throws(()=>run([row(0,airports(0),undefined,1,{datetimeMinute:'invalid'})]));
  assert.throws(()=>run([row(0,airports(0),undefined,-1)]));
  assert.throws(()=>run([row(0,airports(0),undefined,Number.MAX_SAFE_INTEGER),row(0,airports(1))]));
});
