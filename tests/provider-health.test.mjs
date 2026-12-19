import test from 'node:test';
import assert from 'node:assert/strict';
import {providerSummary,readReceipt} from '../admin/provider-health.mjs';
const now=Date.UTC(2026,11,19,8);
const spec=['transitreceipt','GO Transit','METROLINX_API_KEY',4,'github'];
const at=d=>new Date(now+d*3600000).toISOString();
const row=(status,d,s=spec)=>({status,checkedAt:at(d),lastSuccessAt:status==='ok'?at(d):null,key:s[2]});
test('A rejected key takes priority over a working tool, stale receipts and an unreadable check',()=>{
  const good=readReceipt(spec,[row('ok',-4)],null,now);
  const bad=readReceipt(spec,[row('rejected',-2)],good,now);
  assert.equal(bad.lastSuccessAt,good.checkedAt);
  for(const incoming of [null,[row('upstream',-1)],[row('quota',-1)],[row('ok',-4)],[row('ok',-2)],[row('pending',0)],[],[row('ok',24)]]){
    const receipt=readReceipt(spec,incoming,bad,now);
    const summary=providerSummary({at:at(0),rows:[receipt]},now);
    assert.equal(summary.level,'urgent');
    assert.match(summary.text,/Access rejected.*METROLINX_API_KEY/);
  }
  const restored=readReceipt(spec,[row('ok',0)],bad,now);
  assert.equal(providerSummary({at:at(0),rows:[restored]},now).level,'quiet');
  assert.equal(providerSummary({at:at(0),rows:[restored]},now+3600000*6).level,'review');
});
test('Initial Worker setup and a subsequently missing key differ',()=>{
  const worker=['gateclock','Aircraft','SWEDAVIA_FLIGHTINFO_KEY',14,'mobility'];
  const good=readReceipt(worker,[row('ok',-2,worker)],null,now);
  const missing=row('missing',0,worker);
  assert.equal(readReceipt(worker,[missing],null,now).status,'setup');
  assert.equal(readReceipt(worker,[missing],good,now).blocked,'missing');
});
test('Untrusted fields are not copied into the diagnostic result',()=>{
  for (const incoming of [[{status:'ERROR with private information',key:spec[2]}],[row('ok',0),row('ok',-1)],null]){
    const receipt=readReceipt(spec,incoming,null,now);
    assert.equal(receipt.status,'unreadable');
    assert.doesNotMatch(JSON.stringify(receipt),/private/);
  }
});
