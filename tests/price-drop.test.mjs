import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {cents, compare, keys} from '../connections/price-drop/model.mjs';
const samples = JSON.parse(readFileSync(new URL('../connections/price-drop/samples.json', import.meta.url)));
const [parcel, store, border] = samples;
test('Canadian decimal comma or point, no ambiguous thousands, partial cents or unknown amounts', () => {
  for (const input of ['',' ',null,undefined,'+3','3,141','1,200.25','23e2','-0.01','1.2.3','0x2','100000000']) {
    assert.equal(cents(input), null);
  }
  for (const input of [' 9,1 ', '9.10', '09.1']) assert.equal(cents(input), 910);
  assert.equal(cents('.01'), 1);
  assert.equal(cents('0'), 0);
});
test('mail separates the $50 price difference, cash and the reward change', () => {
  const x = compare(parcel);
  assert.deepEqual([x.gap, x.cash, x.rewards], [5000,2850,-100]);
  assert.deepEqual(x.net, {keep:0,rebuy:2750,adjust:4900});
  assert.equal(x.postageLimit, -750);
  assert.deepEqual(x.winners, ['adjust']);
});
test('free return and smaller credit favour buying again, 24.50 is exactly a tie', () => {
  assert.deepEqual(compare(store).winners, ['rebuy']);
  assert.equal(compare(store).postageLimit, 2450);
  assert.deepEqual(compare({...store,postage:'24.50'}).winners.sort(), ['adjust','rebuy']);
  assert.deepEqual(compare({...store,postage:'24.51'}).winners, ['adjust']);
});
test('without an adjustment, another delivery can cost more than the price drop', () => {
  const x = compare({...border, credit:'500'}, false);
  assert.deepEqual(x.net, {keep:0,rebuy:-700});
  assert.equal(x.postageLimit, 1700);
  const confirmed = compare({...border, recovered:'17'}, false);
  assert.equal(confirmed.cash,1100);
  assert.equal(confirmed.net.rebuy,1000);
  assert.equal(confirmed.postageLimit,3400);
  assert.deepEqual(x.winners, ['keep']);
  assert.deepEqual(compare({...border,postage:'17'}, false).winners, ['keep','rebuy']);
});
test('a cleared or invalid field cannot silently disappear from a total', () => {
  for (const key of keys) assert.deepEqual(compare({...parcel,[key]:''}), {missing:[key]});
  assert.deepEqual(compare(border), {missing:['credit','clawback']});
  for (const entry of samples) assert.deepEqual(compare(entry,entry.credit !== null).missing, []);
});
test('extra rewards, a net loss on both paths, and zero costs', () => {
  const zero = Object.fromEntries(keys.map(k=>[k,'0']));
  assert.equal(compare(zero).winners.length, 3);
  assert.equal(compare({...zero, earned:'3.01'}).net.rebuy, 301);
  const both = compare({...zero, clawback:'1', checkout:'0.09'});
  assert.deepEqual(both.winners, ['keep']);
  assert.equal(both.postageLimit, -9);
});
