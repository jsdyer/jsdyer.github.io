import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {explorers} from '../assets/activity-explorers.mjs';

const tools = JSON.parse(readFileSync(new URL('../assets/activity-explorers.json', import.meta.url)));

function fixture(tool) {
  const features = tools[tool].features;
  const marks = [], tasks = [];
  const nodes = {'archive-ready':{}, reset:{hidden:true}, controls:{}, shelf:{}, feedback:{textContent:''}, board:{hidden:false}};
  const doc = {
    defaultView:{setTimeout(fn) {tasks.push(fn);}},
    getElementById:id => nodes[id],
    querySelectorAll:selector => selector === '#results th a' ? nodes.results : []
  };
  const track = (...mark) => {
    const [id, value] = mark;
    assert.ok(Object.hasOwn(features, id));
    if (value !== undefined) assert.ok(Object.hasOwn(features[id].choices, value));
    marks.push(mark);
  };
  function send(type, id, value, selector, checked=false) {
    const target = {
      ownerDocument:doc, id, checked, get value() {
        if (value === undefined) throw Error('Unexpected read of private input');
        return value;
      },
      closest:() => target, matches:css => css === selector
    };
    explorers(tool, {type, target}, track, features);
  }
  return {marks, send, nodes, settle:() => tasks.splice(0).forEach(fn => fn())};
}

test('extension counts exclude untouched defaults and validation failures without reading input', () => {
  const {nodes, marks, send, settle} = fixture('domainalmanac');
  send('input', 'keyword');
  send('change', 'tld');
  nodes.results = [{textContent:'.ca'}];
  send('submit', 'controls');
  nodes.feedback.textContent = 'Unknown extension';
  settle();
  send('submit', 'controls');
  nodes.feedback.textContent = '';
  nodes.results = [{textContent:'.ca'}, {textContent:'.org'}, {textContent:'.unlisted'}];
  settle();
  send('change', 'period', '1m');
  send('click', '', 'price_avg', '#metrics button');
  send('submit', 'keyword-form');
  assert.deepEqual(marks, [
    ['comparison'], ['comparison'], ['comparison'], ['comparison-ready'],
    ['extension','org'], ['extension','other'], ['period','month'],
    ['measure','average'], ['keyword']
  ]);
});

test('only published controls count, never imported case data, a quiz choice or search text', () => {
  const {nodes, marks, send} = fixture('robotwatch');
  nodes.reset.hidden = false;
  send('click', '', undefined, '#cases button.case');
  send('change', 'compare');
  send('click', 'play');
  send('input', 'search');
  send('change', 'search');
  send('change', 'load');
  send('click', '', 'unlisted', '.rp-rules button');
  send('click', '', 'sitemap', '.rp-rules button');
  nodes.reset.hidden = true;
  send('change', 'search');
  send('change', 'guide-query');
  send('click', '', undefined, '#cases button.case');
  assert.deepEqual(marks, [['pattern','sitemap'], ['filters'], ['crawler-filters'], ['case']]);
});

test('shelf filters and transfer estimates count committed changes without accessing values', () => {
  const {marks, send} = fixture('sharewareshelf');
  send('input', 'inside');
  send('input', 'bytes');
  assert.deepEqual(marks, []);
  send('change', 'q');
  send('change', 'inside');
  send('change', 'bytes');
  assert.deepEqual(marks, [['filters'], ['filters'], ['estimate']]);
});

test('modem choices are fixed and queue and budget completions need a real result', () => {
  const {nodes, marks, send, settle} = fixture('sharewareshelf');
  send('change', 'speed', 'unlisted');
  send('change', 'batchSpeed', '53.2');
  send('click', 'smallDisk');
  nodes.queue = {childElementCount:0};
  send('click', 'enqueue');
  send('click', 'fits');
  settle();
  assert.deepEqual(marks, [['modem','kb53'], ['floppy','fits'], ['budget']]);
  send('click', 'enqueue');
  nodes.queue.childElementCount = 1;
  send('click', 'long');
  nodes.sized = {value:'long'};
  nodes.shelf.childElementCount = 2;
  settle();
  assert.deepEqual(marks.slice(3), [['budget'], ['queue-add'], ['budget-results','long']]);
});

test('word comparisons use existing retail activity labels without reading either word', () => {
  const {marks, send} = fixture('domainalmanac');
  send('input', 'one');
  send('input', 'two');
  send('click', 'other-words');
  send('change', 'pair');
  send('change', 'place');
  send('change', 'trim', undefined, undefined, true);
  send('change', 'trim');
  send('click', 'reverse-position');
  send('submit', 'word-form');
  assert.deepEqual(marks, [['example'], ['keyword'], ['outlier'], ['keyword'], ['keyword']]);
});
