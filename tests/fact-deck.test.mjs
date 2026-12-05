import {test} from 'node:test';
import assert from 'node:assert/strict';
import factDeck from '../assets/fact-deck.mjs';

const cards = topics => [...topics].map((topic, id) => ({id, topic}));

test('every subject appears before a repeat and every card before reuse', () => {
  const rows = cards('aaabbbcccddd');
  const draw = factDeck(rows);
  let last;
  for (let cycle = 0; cycle < 4; cycle++) {
    const seen = new Set();
    for (let pass = 0; pass < 3; pass++) {
      const topics = new Set();
      for (let n = 0; n < 4; n++) {
        const row = draw();
        assert.notEqual(row.topic, last);
        last = row.topic;
        topics.add(row.topic);
        seen.add(row.id);
      }
      assert.equal(topics.size, 4);
    }
    assert.equal(seen.size, rows.length);
  }
});

test('counts an already visible card and finishes uneven subjects', () => {
  const rows = cards('aaaabc');
  const draw = factDeck(rows, rows[0]);
  const order = [rows[0], ...Array.from({length:5}, draw)];
  assert.equal(new Set(order.slice(0,3).map(row => row.topic)).size, 3);
  assert.equal(new Set(order).size, 6);
  assert.notEqual(draw(), order.at(-1));
});

test('a single subject can roll over without repeating the last card', () => {
  const draw = factDeck(cards('aa'));
  const first = draw(), second = draw();
  assert.notEqual(first, second);
  assert.equal(draw(), first);
});

test('loading more cards preserves the current pass and includes them on later passes', () => {
  const rows = cards('abc');
  const draw = factDeck(rows);
  const first = draw();
  const extra = {topic:first.topic, id:3};
  draw.add(first);
  draw.add(extra);
  assert.equal(new Set([first.topic, draw().topic, draw().topic]).size, 3);
  assert.equal(draw(), extra);
  assert.deepEqual(new Set(Array.from({length:4}, draw)), new Set([...rows, extra]));
});
