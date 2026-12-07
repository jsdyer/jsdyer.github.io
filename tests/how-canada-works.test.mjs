import test from 'node:test';
import assert from 'node:assert/strict';
import {
  energy,
  fridges,
  trip,
  packet,
  flow,
  sale,
} from '../assets/how-canada-works/model.mjs';
test('annual label difference, purchase premium and zero electricity rate', () => {
  const inputs = { one: 0, two: 1, rate: 15, years: 10, premium: 100 };
  assert.deepEqual(energy(inputs), {
    annual: 12.6,
    net: 26,
    payback: 100 / 12.6,
  });
  assert.equal(energy({ ...inputs, rate: 0 }).payback, null);
  fridges.push(['fixture', 1000, 500, 0]);
  try {
    assert.ok(energy({ ...inputs, two: fridges.length - 1 }).net < 0);
  } finally {
    fridges.pop();
  }
});
test('a round trip includes two transmissions and just one extra delay', () => {
  const m = trip({ km: 5000, mb: 100, bytes: 1500, extra: 2 });
  assert.equal(m.total, 52.24);
  assert.equal(packet(m.stages, 0).position, 0);
  assert.equal(packet(m.stages, 26).position, 1);
  assert.ok(packet(m.stages, m.total).position < 1e-12);
  assert.equal(packet([1, 2, 0, 1, 2], 3).i, 3);
});
test('both edge strips still flow at zero centre velocity', () => {
  assert.equal(flow({ wide: 10, deep: 2, speed: 1 }).total, 22);
  assert.equal(flow({ wide: 10, deep: 4, speed: 0.5 }).total, 22);
  assert.equal(flow({ wide: 2, deep: 0.5, speed: 0 }).total, 2);
});
test('gross margins, losses and upward rounding to a cent', () => {
  assert.deepEqual(sale({ cost: 80, price: 100, goal: 25 }), {
    profit: 20,
    margin: 0.2,
    markup: 0.25,
    target: 106.67,
  });
  assert.deepEqual(sale({ cost: 100, price: 25, goal: 20 }), {
    profit: -75,
    margin: -3,
    markup: -0.75,
    target: 125,
  });
  assert.equal(sale({ cost: 0.07, price: 0.1, goal: 30 }).target, 0.1);
});
