import test from 'node:test';
import assert from 'node:assert/strict';
import {models as m} from '../assets/question-models.mjs';

test('sale volumes change the average even at fixed prices',()=>{
  assert.match(m.grocery(6,2,4,8)[0],/4\.40/);
  assert.match(m.grocery(6,8,4,2)[0],/5\.60/);
  assert.match(m.grocery(6,0,4,0)[0],/at least one/);
});
test('transport can reverse the cheaper port',()=>{
  assert.match(m.peering(500,250,250,650)[2],/Canadian route costs/);
  assert.match(m.peering(500,250,250,450)[2],/US route costs/);
  assert.match(m.peering(500,250,250,500)[2],/tie/);
});
test('tuition totals and parcel charges',()=>{
  assert.match(m.tuition(8021,42062,4)[2],/136,164/);
  assert.match(m.imports(100,10,13,5,9.95)[0],/139\.25/);
});
test('relative heights, losses and independent bus offsets',()=>{
  assert.equal(m.tide(1.6,1.9)[0],'30 cm above prediction');
  assert.equal(m.tide(0,-1)[0],'100 cm below prediction');
  assert.match(m.voltage(10,100)[1],/1%/);
  assert.match(m.bus(-372,52)[0],/6 min 12 sec early.*52 sec late/);
  assert.match(m.bus(-372,52)[1],/7 min 4 sec before/);
  assert.match(m.bus(30,0)[1],/30 sec after/);
});
