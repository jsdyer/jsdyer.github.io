import test from 'node:test';
import assert from 'node:assert/strict';
import {providerRows,providerSummary,readReceipt} from '../admin/provider-health.mjs';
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
test('A credential pair has one alert and needs a simultaneous successful response to recover',()=>{
  const specs=['ID','SECRET'].map(s=>['gridpulse','RTE','RTE_CLIENT_'+s,42,'github']);
  const read=(receipts,old=[])=>specs.map((s,i)=>readReceipt(s,receipts,old[i],now,false,specs));
  const failed=read(specs.map(s=>row('rejected',-4,s)));
  assert.equal(providerSummary({rows:failed,at:at(0)},now).label,'1 failed');
  const [a,b]=specs.map(s=>row('ok',0,s));
  for(const incoming of [[a],[a,b,b],[a,row('ok',-2,specs[1])],[a,{...b,lastSuccessAt:null}]]){
    const rows=read(incoming,failed);
    assert.ok(rows.every(r=>r.blocked==='rejected'));
    assert.equal(providerSummary({rows,at:at(0)},now).level,'urgent');
  }
  const partial=read([row('pending',-1,specs[0]),row('missing',-1,specs[1])],failed);
  assert.deepEqual(providerRows(partial,now)[0].missing,['RTE_CLIENT_SECRET']);
  const summary=providerSummary({rows:read([a,b],partial),at:at(0)},now);
  assert.equal(summary.level,'quiet');
  assert.match(summary.note,/2 credentials · 1 provider check/);
});

test('Expiry windows are an independent warning and accept only coarse AEMET hints',()=>{
  const a=['weatherarchive','AEMET','AEMET_API_KEY',36,'github'];
  const get=(expiryWindow,s=a)=>readReceipt(s,[{...row('ok',0,s),expiryWindow}],null,now);
  const summary=hint=>providerSummary({at:at(0),rows:[get(hint)]},now);
  assert.equal(summary('expired').level,'urgent');
  assert.equal(summary('within60').level,'review');
  assert.match(summary('within14').text,/within 14 days/);
  assert.equal(summary('over60').level,'quiet');
  assert.equal(get('private').expiryWindow,null);
  assert.equal(get('within7',spec).expiryWindow,null);
  assert.equal(readReceipt(a,[],get('within7'),now).expiryWindow,'within7');
});
test('Worker pairs direct missing-field repairs to Cloudflare',()=>{
  const pair=['DB_CLIENT_ID','DB_CLIENT_SECRET'].map(k=>['transitreceipt','Deutsche Bahn FaSta',k,14,'mobility']);
  const rows=pair.map(s=>readReceipt(s,[row('missing',0,s)],readReceipt(s,[row('ok',-1,s)],null,now),now));
  assert.match(providerRows(rows,now)[0].detail,/Worker secrets/);
});

test('upstream faults show a numeric provider error independently from inventory access',()=>{
  const read=httpStatus=>readReceipt(spec,[{...row('upstream',-1),httpStatus}],null,now);
  const summary=providerSummary({rows:[read(500)],at:at(0),inventory:{unavailable:true}},now);
  assert.equal(summary.label,'1 provider issue');
  assert.match(summary.text,/Provider unavailable \(HTTP 500\)/);
  assert.match(summary.note,/1 provider check · 1 failed/);
  assert.doesNotMatch(summary.note,/0 need setup/);
  assert.match(summary.warning,/Private inventory unavailable/);
  for(const code of [true,'500 private',399,600,null,{}])assert.equal(read(code).httpStatus,null);
  const prior=readReceipt(spec,[row('rejected',-2)],null,now);
  const newer=readReceipt(spec,[{...row('upstream',-1),httpStatus:503}],prior,now);
  const held=providerSummary({at:at(0),rows:[newer]},now);
  assert.match(held.text,/Access rejected/);
  assert.doesNotMatch(held.text,/503/);
});

test('WTO matched coverage problems are separate from rejection and unknown errors',()=>{
  const wto=['exportneighbours','WTO Time Series','WTO_API_KEY',48,'github'];
  for(const [status,reason,text] of [['invalid','old_series',/WTO coverage incomplete/],['invalid','other',/Unexpected data/],['rejected','old_series',/Access rejected/]]){
    const receipt=readReceipt(wto,[{...row(status,0,wto),reason}],null,now);
    assert.match(providerSummary({at:at(0),rows:[receipt]},now).text,text);
  }
});
