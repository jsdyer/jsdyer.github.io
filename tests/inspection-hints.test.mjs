import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {inspectionHints} from '../services/cloudflare-edge/inspection-hints.mjs';

const key='c'.repeat(64),url='https://example.test/private/inspection-hints';
const hash=x=>createHash('sha256').update(x).digest('hex');
const env={INSPECTION_HINT_DIGEST:hash(key)};
const request=(k=key,suffix='')=>new Request(url+suffix,{headers:{Authorization:'Bearer '+k}});
const now=Date.parse('2027-01-15T12:08:13Z');
test('private selection feed rejects unknown callers, methods and query parameters before any read',async()=>{
  let reads=0;
  for(const req of [request('a'.repeat(64)),request(''),request(key,'?p=xyz'),new Request(url),new Request(request(),{method:'POST'})]){
    const r=await inspectionHints(req,env,now,()=>reads++);
    assert.equal(r.status,404);
    assert.match(r.headers.get('cache-control'),/no-store/);
  }
  assert.equal(reads,0);
});
test('only the latest verified web Googlebot success per exact path survives as a digest',async()=>{
  const row=(minute,path='/one/',ua='Googlebot/2.1',code=200)=>({
    dimensions:{datetimeMinute:'2027-01-15T11:'+minute+':00Z',clientRequestPath:path,userAgent:ua,edgeResponseStatus:code},
    avg:{sampleInterval:2}});
  const calls=[];
  const r=await inspectionHints(request(),env,now,(_,range,query)=>{
    assert.match(query,/verifiedBotCategory:"Search Engine Crawler"/);
    assert.match(query,/clientRequestHTTPMethodName:"GET"/);
    assert.match(query,/clientRequestHTTPHost:"coolcode.ca"/);
    assert.doesNotMatch(query,/clientIP|clientRequestQuery/i);
    calls.push(range);
    return range.end==='2027-01-15T12:00:00.000Z'?
      [row(12),row(56,'/one/',undefined,304),row(59,'/one/',undefined,404),
       row(30,'/media/','Googlebot-Image/1.0'),row(44,'/no/','FakeGooglebot/2.1'),
       row(18,'/one/?s=private'),row(59,'/redirect/',undefined,301),row(39,'/deep/a/')]:[];
  });
  const data=await r.json();
  assert.equal(calls.length,18);
  assert.equal(data.sampled,true);
  assert.deepEqual(data.visits,[[hash('/one/'),'2027-01-15T11:56:00.000Z',304],[hash('/deep/a/'),'2027-01-15T11:39:00.000Z',200]]);
  assert.doesNotMatch(JSON.stringify(data),/Googlebot|private|one|deep/);
});
test('permission errors and truncation fail closed without provider data',async()=>{
  for(const read of [()=>Promise.reject(Error('private')),()=>Array(5000)]){
    const r=await inspectionHints(request(),env,now,read);
    assert.equal(r.status,503);
    assert.doesNotMatch(await r.text(),/private/);
  }
});
